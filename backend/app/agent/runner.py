"""Agent runner for orchestrating the conversion pipeline."""

import json
from typing import Optional, Dict, Any, List
from datetime import datetime
import groq

from ..core.config import settings
from ..core.storage import JobStorage
from ..models.job import JobMetadata, JobStatus, PipelineStep
from .tools import TOOL_DEFINITIONS, ToolExecutor
from .prompts import SYSTEM_PROMPT, PLANNING_PROMPT
from .multi_agent_runner import MultiAgentRunner


class AgentRunner:
    """Orchestrates the agentic conversion pipeline."""
    
    def __init__(self, job_id: str, storage: JobStorage, metadata: JobMetadata):
        self.job_id = job_id
        self.storage = storage
        self.metadata = metadata
        self.tool_executor = ToolExecutor(job_id, storage)
        self.max_steps = 20
        self.waiting_for_user_input = False
        self.user_input_type: Optional[str] = None
    
    def run(self) -> JobMetadata:
        """Run the full pipeline using the AI agent."""
        # Check if Multi-Agent workflow is enabled (Groq required)
        if settings.use_multi_agent and settings.groq_api_key:
            try:
                multi_agent = MultiAgentRunner(self.job_id, self.storage, self.metadata)
                return multi_agent.run()
            except Exception as e:
                self.metadata.add_log("orchestrator", f"Multi-agent workflow failed, falling back: {e}")
        
        # Check if Groq is configured
        if not settings.groq_api_key:
            # Fall back to deterministic pipeline
            return self._run_deterministic()
        
        try:
            return self._run_with_agent()
        except Exception as e:
            # Fall back to deterministic on agent failure
            self.metadata.add_log("agent", f"Agent failed, using deterministic pipeline: {e}")
            return self._run_deterministic()
    
    def _run_with_agent(self) -> JobMetadata:
        """Run pipeline with Groq agent orchestration."""
        client = groq.Groq(api_key=settings.groq_api_key)
        
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Process job {self.job_id}. Start the conversion pipeline."}
        ]
        
        for step_num in range(self.max_steps):
            # Call Groq
            response = client.chat.completions.create(
                model=settings.groq_model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )
            
            message = response.choices[0].message
            
            # Check if agent wants to call tools
            if message.tool_calls:
                for tool_call in message.tool_calls:
                    tool_name = tool_call.function.name
                    arguments = json.loads(tool_call.function.arguments)
                    
                    # Track step
                    step = self.metadata.add_step(tool_name)
                    self._update_status_for_step(tool_name)
                    
                    # Execute tool
                    result = self.tool_executor.execute(tool_name, arguments)
                    
                    # Check for user input request
                    if result.get("action") == "request_user_input":
                        self.waiting_for_user_input = True
                        self.user_input_type = result.get("input_type")
                        self.metadata.update_status(JobStatus.AWAITING_INPUT)
                        self.metadata.complete_step(tool_name, result)
                        self._save_metadata()
                        return self.metadata
                    
                    # Complete step
                    self.metadata.complete_step(
                        tool_name,
                        result if "error" not in result else None,
                        result.get("error")
                    )
                    
                    # Add logs from tool
                    for log in result.get("logs", []):
                        self.metadata.add_log(tool_name, log)
                    
                    # Add result to conversation
                    messages.append(message.model_dump())
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result, default=str)
                    })
                    
                    # Check for finalization
                    if tool_name == "finalize_job":
                        if result.get("status") == "completed":
                            self.metadata.update_status(JobStatus.COMPLETED)
                        else:
                            self.metadata.update_status(JobStatus.NEEDS_REVIEW)
                            self.metadata.needs_manual_review = True
                        
                        self._save_metadata()
                        return self.metadata
            else:
                # No tool calls, conversation ended
                break
        
        # Max steps reached
        self.metadata.update_status(JobStatus.NEEDS_REVIEW)
        self.metadata.needs_manual_review = True
        self.metadata.error = "Max agent steps reached"
        self._save_metadata()
        return self.metadata
    
    def _run_deterministic(self) -> JobMetadata:
        """Run pipeline with deterministic steps (no AI agent)."""
        steps = [
            ("preprocess_image", JobStatus.PREPROCESS),
            ("detect_features", JobStatus.DETECT),
            ("run_ocr_extraction", JobStatus.OCR),
            ("vectorize_geometry", JobStatus.VECTORIZE),
            ("calibrate_scale", JobStatus.SCALE),
            ("validate_and_repair", JobStatus.VALIDATE),
            ("build_dxf_export", JobStatus.BUILD_DXF),
            ("finalize_conversion", JobStatus.COMPLETED),
        ]
        
        for tool_name, status in steps:
            step = self.metadata.add_step(tool_name)
            self.metadata.update_status(status)
            self._save_metadata()
            
            # Build arguments
            args = {"reason": "deterministic pipeline"}
            if tool_name == "finalize_conversion":
                args = {
                    "success": True,
                    "notes": "Completed via deterministic pipeline"
                }
            
            # Execute
            result = self.tool_executor.execute(tool_name, args)
            
            # Check for errors
            if "error" in result:
                self.metadata.complete_step(tool_name, None, result["error"])
                
                # Check for user input needed
                if result.get("action") == "request_user_input":
                    self.waiting_for_user_input = True
                    self.user_input_type = result.get("input_type")
                    self.metadata.update_status(JobStatus.AWAITING_INPUT)
                    self._save_metadata()
                    return self.metadata
                
                # Continue to next step on non-fatal errors
                continue
            
            # Add logs
            for log in result.get("logs", []):
                self.metadata.add_log(tool_name, log)
            
            self.metadata.complete_step(tool_name, result)
            
            # Check scale confidence
            if tool_name == "calibrate_scale":
                scale_info = result.get("scale_info", {})
                if scale_info.get("confidence", 0) < 0.85:
                    # Request user input
                    self.waiting_for_user_input = True
                    self.user_input_type = "scale"
                    self.metadata.update_status(JobStatus.AWAITING_INPUT)
                    self._save_metadata()
                    return self.metadata
            
            self._save_metadata()
        
        # Complete
        self.metadata.update_status(JobStatus.COMPLETED)
        self._save_metadata()
        return self.metadata
    
    def _update_status_for_step(self, tool_name: str) -> None:
        """Update job status based on current step."""
        status_map = {
            "preprocess_image": JobStatus.PREPROCESS,
            "detect_features": JobStatus.DETECT,
            "run_ocr_extraction": JobStatus.OCR,
            "vectorize_geometry": JobStatus.VECTORIZE,
            "calibrate_scale": JobStatus.SCALE,
            "build_dxf_export": JobStatus.BUILD_DXF,
            "validate_and_repair": JobStatus.VALIDATE,
        }
        
        if tool_name in status_map:
            self.metadata.update_status(status_map[tool_name])
            self._save_metadata()
    
    def _save_metadata(self) -> None:
        """Save current metadata to storage."""
        self.storage.save_metadata_sync(self.metadata.model_dump())
    
    def resume_with_user_input(self, user_input: Dict[str, Any]) -> JobMetadata:
        """Resume pipeline after receiving user input."""
        if not self.waiting_for_user_input:
            return self.metadata
        
        self.waiting_for_user_input = False
        
        if self.user_input_type == "scale":
            # Apply user scale calibration
            from ..services.scaler import calibrate_from_points
            
            result = calibrate_from_points(
                user_input["point1"],
                user_input["point2"],
                user_input["distance"],
                user_input.get("unit", "feet")
            )
            
            self.tool_executor.context["scale_info"] = result["scale_info"]
            
            step = self.metadata.add_step("user_scale_input")
            self.metadata.complete_step("user_scale_input", result)
        
        # Continue with remaining steps
        remaining_steps = [
            ("validate_and_repair", JobStatus.VALIDATE),
            ("build_dxf_export", JobStatus.BUILD_DXF),
            ("finalize_conversion", JobStatus.COMPLETED),
        ]
        
        for tool_name, status in remaining_steps:
            step = self.metadata.add_step(tool_name)
            self.metadata.update_status(status)
            self._save_metadata()
            
            args = {"reason": "continuing after user input"}
            if tool_name == "finalize_conversion":
                args = {
                    "success": True,
                    "notes": "Completed with user scale input"
                }
            
            result = self.tool_executor.execute(tool_name, args)
            
            if "error" not in result:
                self.metadata.complete_step(tool_name, result)
            else:
                self.metadata.complete_step(tool_name, None, result["error"])
            
            for log in result.get("logs", []):
                self.metadata.add_log(tool_name, log)
            
            self._save_metadata()
        
        self.metadata.update_status(JobStatus.COMPLETED)
        self._save_metadata()
        return self.metadata


def run_pipeline(job_id: str) -> Dict[str, Any]:
    """Entry point for running the pipeline."""
    storage = JobStorage(job_id)
    
    # Load metadata
    metadata_dict = storage.load_metadata_sync()
    if not metadata_dict:
        return {"error": "Job not found"}
    
    metadata = JobMetadata(**metadata_dict)
    
    # Create and run agent
    runner = AgentRunner(job_id, storage, metadata)
    result_metadata = runner.run()
    
    return result_metadata.model_dump()


def resume_pipeline_with_input(job_id: str, user_input: Dict[str, Any]) -> Dict[str, Any]:
    """Resume pipeline after user input."""
    storage = JobStorage(job_id)
    
    metadata_dict = storage.load_metadata_sync()
    if not metadata_dict:
        return {"error": "Job not found"}
    
    metadata = JobMetadata(**metadata_dict)
    
    if metadata.status != JobStatus.AWAITING_INPUT:
        return {"error": "Job is not awaiting input"}
    
    runner = AgentRunner(job_id, storage, metadata)
    runner.waiting_for_user_input = True
    runner.user_input_type = "scale"
    
    # Load context
    features = storage.load_json_sync(storage.extracted_json_path)
    if features:
        runner.tool_executor.context["features"] = features
    
    geometry = storage.load_json_sync(storage.vectorized_json_path)
    if geometry:
        runner.tool_executor.context["geometry"] = geometry
    
    result_metadata = runner.resume_with_user_input(user_input)
    
    return result_metadata.model_dump()
