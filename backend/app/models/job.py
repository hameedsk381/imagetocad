"""Job models and status tracking."""

from datetime import datetime
from enum import Enum
from typing import Optional, Any
from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    """Job processing status."""
    PENDING = "pending"
    UPLOADING = "uploading"
    PREPROCESS = "preprocess"
    DETECT = "detect"
    OCR = "ocr"
    VECTORIZE = "vectorize"
    SCALE = "scale"
    BUILD_DXF = "build_dxf"
    VALIDATE = "validate"
    REPAIR = "repair"
    FINAL_EXPORT = "final_export"
    AWAITING_INPUT = "awaiting_input"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


class InputType(str, Enum):
    """Detected input file type."""
    RASTER_IMAGE = "raster_image"
    VECTOR_PDF = "vector_pdf"
    SCANNED_PDF = "scanned_pdf"
    UNKNOWN = "unknown"


class PipelineStep(BaseModel):
    """A single step in the pipeline."""
    name: str
    status: str = "pending"  # pending, running, completed, failed, skipped
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    logs: list[str] = Field(default_factory=list)
    error: Optional[str] = None
    result: Optional[dict[str, Any]] = None


class ScaleInfo(BaseModel):
    """Scale calibration information."""
    method: str = "unknown"  # auto, user_input, default
    scale_factor: float = 1.0  # pixels to real-world units
    unit: str = "feet"  # feet or meters
    confidence: float = 0.0
    reference_dimension: Optional[str] = None  # e.g., "74'-7\""
    user_points: Optional[list[list[float]]] = None  # [[x1,y1], [x2,y2]]
    user_distance: Optional[float] = None


class QAResult(BaseModel):
    """Quality assurance check result."""
    passed: bool
    iteration: int
    issues_found: list[str] = Field(default_factory=list)
    issues_fixed: list[str] = Field(default_factory=list)
    remaining_warnings: list[str] = Field(default_factory=list)


class JobMetadata(BaseModel):
    """Complete job metadata."""
    job_id: str
    filename: str
    file_size_bytes: int
    input_type: InputType = InputType.UNKNOWN
    status: JobStatus = JobStatus.PENDING
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    
    # Pipeline tracking
    current_step: Optional[str] = None
    steps: list[PipelineStep] = Field(default_factory=list)
    
    # Scale info
    scale_info: Optional[ScaleInfo] = None
    
    # QA tracking
    qa_iterations: int = 0
    qa_results: list[QAResult] = Field(default_factory=list)
    
    # Results
    extraction_summary: Optional[dict[str, int]] = None  # counts by type
    conversion_report: Optional[dict[str, Any]] = None
    
    # Error handling
    error: Optional[str] = None
    needs_manual_review: bool = False
    
    def update_status(self, status: JobStatus) -> None:
        """Update job status and timestamp."""
        self.status = status
        self.updated_at = datetime.utcnow()
        if status == JobStatus.COMPLETED:
            self.completed_at = datetime.utcnow()
    
    def add_step(self, name: str) -> PipelineStep:
        """Add a new pipeline step."""
        step = PipelineStep(name=name, status="running", started_at=datetime.utcnow())
        self.steps.append(step)
        self.current_step = name
        return step
    
    def complete_step(self, name: str, result: Optional[dict] = None, error: Optional[str] = None) -> None:
        """Mark a step as completed or failed."""
        for step in self.steps:
            if step.name == name:
                step.completed_at = datetime.utcnow()
                if step.started_at:
                    step.duration_seconds = (step.completed_at - step.started_at).total_seconds()
                step.status = "failed" if error else "completed"
                step.error = error
                step.result = result
                break
    
    def add_log(self, step_name: str, message: str) -> None:
        """Add a log message to a step."""
        for step in self.steps:
            if step.name == step_name:
                step.logs.append(f"[{datetime.utcnow().strftime('%H:%M:%S')}] {message}")
                break


class JobCreateResponse(BaseModel):
    """Response when creating a new job."""
    job_id: str
    status: JobStatus
    message: str


class JobStatusResponse(BaseModel):
    """Response for job status queries."""
    job_id: str
    status: JobStatus
    current_step: Optional[str]
    steps: list[PipelineStep]
    progress_percent: float
    error: Optional[str] = None
    needs_user_input: bool = False
    user_input_type: Optional[str] = None  # "scale"
    preview_url: Optional[str] = None
    download_url: Optional[str] = None


class ScaleInputRequest(BaseModel):
    """User-provided scale calibration."""
    point1: list[float]  # [x, y]
    point2: list[float]  # [x, y]
    distance: float
    unit: str = "feet"  # feet or meters


class ConversionReport(BaseModel):
    """Final conversion report."""
    job_id: str
    success: bool
    
    # Object counts
    walls_count: int = 0
    doors_count: int = 0
    windows_count: int = 0
    texts_count: int = 0
    dimensions_count: int = 0
    
    # Scale
    scale_method: str = "unknown"
    scale_factor: float = 1.0
    scale_unit: str = "feet"
    
    # QA
    qa_iterations: int = 0
    issues_found: int = 0
    issues_fixed: int = 0
    remaining_warnings: list[str] = Field(default_factory=list)
    
    # Timing
    total_duration_seconds: float = 0.0
    step_durations: dict[str, float] = Field(default_factory=dict)
    
    # Flags
    needs_manual_review: bool = False
    manual_review_reasons: list[str] = Field(default_factory=list)
