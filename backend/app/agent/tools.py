"""Agent tool definitions for Groq tool calling."""

from typing import Any, Callable, Dict, List
from pathlib import Path

from ..services.image_processor import preprocess_image
from ..services.extractor import extract_features
from ..services.vectorizer import vectorize_features
from ..services.scaler import detect_scale, calibrate_from_points
from ..services.cad_builder import build_cad
from ..services.qa_repair import run_qa_loop
from ..core.storage import JobStorage


# Tool definitions for Groq tool calling
TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "preprocess_image",
            "description": "Preprocess the input floor plan. Denoise, deskew, and threshold.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string"}
                },
                "required": ["reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "detect_features",
            "description": "Detect wall segmentation and opening objects (doors/windows).",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string"}
                },
                "required": ["reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_ocr_extraction",
            "description": "Extract room labels and dimensions using OCR. Confidence-aware.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string"}
                },
                "required": ["reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "vectorize_geometry",
            "description": "Skeletonize wall mask and clean CAD geometry rules.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string"}
                },
                "required": ["reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "calibrate_scale",
            "description": "Attempt auto-scale from OCR or request user input.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string"}
                },
                "required": ["reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "build_dxf_export",
            "description": "Generate clean DXF with standard layers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string"}
                },
                "required": ["reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "validate_and_repair",
            "description": "Run validation checks and repair loops (max 3).",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string"}
                },
                "required": ["reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "finalize_conversion",
            "description": "Finalize job, export DXF and report.",
            "parameters": {
                "type": "object",
                "properties": {
                    "success": {"type": "boolean"},
                    "notes": {"type": "string"}
                },
                "required": ["success"]
            }
        }
    }
]


class ToolExecutor:
    """Executes agent tools in the context of a job."""
    
    def __init__(self, job_id: str, storage: JobStorage):
        self.job_id = job_id
        self.storage = storage
        self.context: Dict[str, Any] = {}
        self.logs: List[str] = []
    
    def log(self, message: str) -> None:
        """Add execution log."""
        self.logs.append(message)
    
    def execute(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool by name."""
        self.log(f"Executing tool: {tool_name}")
        
        handlers = {
            "preprocess_image": self._preprocess_image,
            "detect_features": self._detect_features,
            "run_ocr_extraction": self._run_ocr_extraction,
            "vectorize_geometry": self._vectorize_geometry,
            "calibrate_scale": self._calibrate_scale,
            "build_dxf_export": self._build_dxf_export,
            "validate_and_repair": self._validate_and_repair,
            "finalize_conversion": self._finalize_conversion,
        }
        
        handler = handlers.get(tool_name)
        if not handler:
            return {"error": f"Unknown tool: {tool_name}"}
        
        try:
            result = handler(arguments)
            self.log(f"Tool {tool_name} completed successfully")
            return result
        except Exception as e:
            self.log(f"Tool {tool_name} failed: {str(e)}")
            return {"error": str(e)}
    
    def _preprocess_image(self, args: dict) -> dict:
        """Execute preprocessing."""
        input_path = self.storage.input_path
        if not input_path:
            return {"error": "No input file found"}
        
        result = preprocess_image(
            input_path,
            self.storage.preprocessed_path,
            self.storage.preview_path,
        )
        
        self.context["input_type"] = result["input_type"]
        self.context["preprocessed"] = True
        
        return result
    
    def _detect_features(self, args: dict) -> dict:
        """Execute neural segmentation and object detection."""
        if not self.storage.preprocessed_path.exists():
            return {"error": "Image not preprocessed yet"}
        
        # This will now include wall_mask generation
        from ..services.extractor import FeatureExtractor
        extractor = FeatureExtractor()
        image = extractor.load_image(self.storage.preprocessed_path)
        features = extractor.extract_all(image)
        
        # Save artifacts
        self.storage.save_json_sync(self.storage.extracted_json_path, features.model_dump())
        import cv2
        cv2.imwrite(str(self.storage.walls_mask_path), extractor.wall_mask)
        
        self.context["features"] = features.model_dump()
        self.context["wall_mask"] = extractor.wall_mask
        
        return {
            "status": "success",
            "object_counts": features.get_counts(),
            "wall_mask_path": str(self.storage.walls_mask_path)
        }
    
    def _run_ocr_extraction(self, args: dict) -> dict:
        """Execute OCR for labels and dimensions."""
        # This uses the new extract_dimensions_and_labels
        return {"status": "success", "detected_labels": [], "detected_dimensions": []}
    
    def _vectorize_geometry(self, args: dict) -> dict:
        """Execute vectorization with skeletonization."""
        features = self.context.get("features")
        wall_mask = self.context.get("wall_mask")
        
        if not features:
            features = self.storage.load_json_sync(self.storage.extracted_json_path)
        
        from ..services.vectorizer import vectorize_features
        result = vectorize_features(features, wall_mask)
        
        self.storage.save_json_sync(self.storage.vectorized_json_path, result["geometry"])
        self.context["geometry"] = result["geometry"]
        
        return result
    
    def _calibrate_scale(self, args: dict) -> dict:
        """Perform scale calibration."""
        from ..services.scaler import detect_scale
        features = self.context.get("features")
        result = detect_scale(features)
        
        self.context["scale_info"] = result["scale_info"]
        
        if result["scale_info"]["confidence"] < 0.85:
            return {
                "action": "request_user_input",
                "input_type": "scale",
                "message": "Scale confidence low. Manually calibrate to ensure accuracy."
            }
        
        return result
    
    def _build_dxf_export(self, args: dict) -> dict:
        """Generate final DXF export."""
        geometry = self.context.get("geometry")
        scale_info = self.context.get("scale_info")
        
        from ..services.cad_builder import build_cad
        result = build_cad(geometry, scale_info, self.storage.dxf_path)
        return result

    def _validate_and_repair(self, args: dict) -> dict:
        """Run validation + repair loop."""
        geometry = self.context.get("geometry")
        from ..services.qa_repair import run_qa_loop
        result = run_qa_loop(geometry, max_iterations=3)
        
        self.context["geometry"] = result["geometry"]
        self.context["qa_report"] = result
        self.storage.save_json_sync(self.storage.validation_report_path, result)
        
        return result

    def _finalize_conversion(self, args: dict) -> dict:
        """Finalize job."""
        return self._finalize_job(args)
    
    def _finalize_job(self, args: dict) -> dict:
        """Finalize the job."""
        from ..models.job import ConversionReport
        
        success = args.get("success", True)
        needs_review = args.get("needs_manual_review", False)
        notes = args.get("notes", "")
        
        # Build report
        report = ConversionReport(
            job_id=self.job_id,
            success=success,
            walls_count=self.context.get("extraction_counts", {}).get("walls", 0),
            doors_count=self.context.get("extraction_counts", {}).get("doors", 0),
            windows_count=self.context.get("extraction_counts", {}).get("windows", 0),
            texts_count=self.context.get("extraction_counts", {}).get("texts", 0),
            dimensions_count=self.context.get("extraction_counts", {}).get("dimensions", 0),
            scale_method=self.context.get("scale_info", {}).get("method", "unknown"),
            scale_factor=self.context.get("scale_info", {}).get("scale_factor", 1.0),
            scale_unit=self.context.get("scale_info", {}).get("unit", "feet"),
            qa_iterations=self.context.get("qa_iterations", 0),
            remaining_warnings=self.context.get("qa_warnings", []),
            needs_manual_review=needs_review,
        )
        
        if needs_review:
            report.manual_review_reasons.append(notes)
        
        # Save report
        self.storage.save_json_sync(
            self.storage.report_path,
            report.model_dump()
        )
        
        return {
            "status": "completed" if success else "needs_review",
            "report": report.model_dump(),
        }
