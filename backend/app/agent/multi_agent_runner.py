"""Multi-agent orchestrator for the Image-to-CAD pipeline using only Groq models."""

import json
import base64
from typing import Optional, Dict, Any, List
from pathlib import Path
from datetime import datetime

import groq

from ..core.config import settings
from ..core.storage import JobStorage
from ..models.job import JobMetadata, JobStatus
from .tools import ToolExecutor
from .multi_agent_prompts import (
    ARCHITECT_PROMPT, 
    ENGINEER_PROMPT, 
    CRITIC_PROMPT
)


class MultiAgentRunner:
    """Manages the Architect, Engineer, and Critic agents using Groq."""
    
    def __init__(self, job_id: str, storage: JobStorage, metadata: JobMetadata):
        self.job_id = job_id
        self.storage = storage
        self.metadata = metadata
        self.tool_executor = ToolExecutor(job_id, storage)
        self.max_loops = 5
        
        # Initialize Groq client
        self.client = groq.Groq(api_key=settings.groq_api_key) if settings.groq_api_key else None
        
        # Models
        self.vision_model = "llama-3.2-11b-vision-preview"
        self.coding_model = "llama-3.3-70b-versatile"

    def run(self) -> JobMetadata:
        """Execute the multi-agent workflow."""
        if not self.client:
            self.metadata.add_log("orchestrator", "Error: Groq API key not configured.")
            self.metadata.update_status(JobStatus.FAILED)
            return self.metadata

        self.metadata.add_log("orchestrator", "Starting Multi-Agent Workflow (Groq Only)")
        
        architect_json = None
        dxf_path = None
        
        for loop_num in range(self.max_loops):
            self.metadata.add_log("orchestrator", f"Iteration {loop_num + 1}/{self.max_loops}")
            
            # 1. Architect Agent
            if architect_json is None:
                self.metadata.update_status(JobStatus.DETECT)
                self.metadata.add_log("orchestrator", "Calling Architect Agent (Groq Vision)...")
                architect_json = self._run_architect()
                if not architect_json:
                    self.metadata.add_log("orchestrator", "Architect failed to generate JSON")
                    break
                self.storage.save_json_sync(self.storage.base_dir / "architect_output.json", architect_json)
            
            # 2. Engineer Agent
            self.metadata.update_status(JobStatus.BUILD_DXF)
            self.metadata.add_log("orchestrator", "Calling Engineer Agent (Groq Llama-3.3)...")
            engineer_code = self._run_engineer(architect_json)
            if not engineer_code:
                self.metadata.add_log("orchestrator", "Engineer failed to generate code")
                break
            
            # Execute code
            exec_result = self.tool_executor.execute("execute_python", {"code": engineer_code, "reason": "Engineer generation"})
            if exec_result.get("status") == "error":
                self.metadata.add_log("orchestrator", f"Execution error: {exec_result.get('error')}")
                # Feed error back to Engineer
                architect_json["feedback"] = f"Python Execution Error: {exec_result.get('error')}\n{exec_result.get('traceback')}"
                continue
            
            # Ensure output.dxf exists
            dxf_path = self.storage.base_dir / "output.dxf"
            if not dxf_path.exists():
                self.metadata.add_log("orchestrator", "Engineer code ran but output.dxf was not found")
                architect_json["feedback"] = "The code executed successfully but did not create 'output.dxf'. Please ensure the script saves the file to that exact path."
                continue
            
            # 3. Critic Agent
            self.metadata.update_status(JobStatus.VALIDATE)
            self.metadata.add_log("orchestrator", "Calling Critic Agent (Groq Vision) for verification...")
            
            # Render DXF for Critic
            render_path = self.storage.base_dir / f"iteration_{loop_num}_render.png"
            render_result = self.tool_executor.execute("render_dxf", {
                "dxf_path": str(dxf_path),
                "output_image_path": str(render_path)
            })
            
            if "error" in render_result:
                self.metadata.add_log("orchestrator", f"Rendering failed: {render_result['error']}")
                break
                
            critic_feedback = self._run_critic(self.storage.input_path, render_path)
            self.metadata.add_log("critic", critic_feedback)
            
            if "VERIFIED" in critic_feedback.upper():
                self.metadata.add_log("orchestrator", "Critic VERIFIED output. Job complete.")
                self.metadata.update_status(JobStatus.COMPLETED)
                return self.metadata
            else:
                self.metadata.add_log("orchestrator", "Critic found BUGS. Re-looping with Engineer...")
                # Feedback will be used in next _run_engineer call
                architect_json["feedback"] = critic_feedback
        
        self.metadata.update_status(JobStatus.NEEDS_REVIEW)
        return self.metadata

    def _run_architect(self) -> Optional[Dict]:
        """Runs the Architect agent (Groq Vision)."""
        image_data = self._encode_image(self.storage.input_path)
        
        try:
            response = self.client.chat.completions.create(
                model=self.vision_model,
                messages=[
                    {"role": "system", "content": ARCHITECT_PROMPT},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Extract geometric data from this image."},
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_data}"}}
                        ]
                    }
                ],
                response_format={"type": "json_object"}
            )
            return json.loads(self._clean_json(response.choices[0].message.content))
        except Exception as e:
            self.metadata.add_log("orchestrator", f"Architect Error: {str(e)}")
            return None

    def _run_engineer(self, json_data: Dict) -> Optional[str]:
        """Runs the Engineer agent (Groq Llama-3.3)."""
        prompt = f"Input JSON:\n{json.dumps(json_data, indent=2)}\n\n"
        if "feedback" in json_data:
            prompt += f"Feedback to fix:\n{json_data['feedback']}\n\nPlease fix these issues in your Python code."
        
        try:
            response = self.client.chat.completions.create(
                model=self.coding_model,
                messages=[
                    {"role": "system", "content": ENGINEER_PROMPT},
                    {"role": "user", "content": prompt}
                ]
            )
            return self._extract_code(response.choices[0].message.content)
        except Exception as e:
            self.metadata.add_log("orchestrator", f"Engineer Error: {str(e)}")
            return None

    def _run_critic(self, original_path: Path, render_path: Path) -> str:
        """Runs the Critic agent (Groq Vision)."""
        original_data = self._encode_image(original_path)
        render_data = self._encode_image(render_path)
        
        try:
            response = self.client.chat.completions.create(
                model=self.vision_model,
                messages=[
                    {"role": "system", "content": CRITIC_PROMPT},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Image 1 is original, Image 2 is CAD render. Analyze discrepancies."},
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{original_data}"}},
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{render_data}"}}
                        ]
                    }
                ]
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"ERROR: Critic Vision Call failed: {str(e)}"

    def _encode_image(self, image_path: Path) -> str:
        """Helper to base64 encode images."""
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')

    def _extract_code(self, text: str) -> str:
        """Extracts python code from markdown code blocks."""
        if "```python" in text:
            return text.split("```python")[1].split("```")[0].strip()
        elif "```" in text:
            return text.split("```")[1].split("```")[0].strip()
        return text.strip()

    def _clean_json(self, text: str) -> str:
        """Clean JSON string from possible markdown blocks."""
        if "```json" in text:
            return text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            return text.split("```")[1].split("```")[0].strip()
        return text.strip()
