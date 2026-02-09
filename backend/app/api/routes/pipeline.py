"""Pipeline execution endpoints."""

from typing import Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from ...core.storage import JobStorage
from ...models.job import JobMetadata, JobStatus, ScaleInputRequest
from ...agent.runner import run_pipeline, resume_pipeline_with_input

router = APIRouter(prefix="/pipeline", tags=["Pipeline"])


class RunPipelineRequest(BaseModel):
    """Request to start pipeline."""
    job_id: str


class RunPipelineResponse(BaseModel):
    """Response for pipeline start."""
    job_id: str
    status: str
    message: str


class ScaleCalibrationRequest(BaseModel):
    """User-provided scale calibration."""
    job_id: str
    point1: list[float]
    point2: list[float]
    distance: float
    unit: str = "feet"


def run_pipeline_background(job_id: str):
    """Background task to run the pipeline."""
    try:
        run_pipeline(job_id)
    except Exception as e:
        # Update job with error
        storage = JobStorage(job_id)
        metadata_dict = storage.load_metadata_sync()
        if metadata_dict:
            metadata_dict["status"] = JobStatus.FAILED.value
            metadata_dict["error"] = str(e)
            storage.save_metadata_sync(metadata_dict)


@router.post("/run", response_model=RunPipelineResponse)
async def start_pipeline(
    request: RunPipelineRequest,
    background_tasks: BackgroundTasks
):
    """
    Start the conversion pipeline for a job.
    
    The pipeline runs asynchronously. Use GET /status/{job_id} to check progress.
    """
    job_id = request.job_id
    storage = JobStorage(job_id)
    
    # Check job exists
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    metadata = JobMetadata(**metadata_dict)
    
    # Check job status
    if metadata.status not in [JobStatus.PENDING, JobStatus.FAILED]:
        if metadata.status == JobStatus.COMPLETED:
            return RunPipelineResponse(
                job_id=job_id,
                status=metadata.status.value,
                message="Job already completed"
            )
        return RunPipelineResponse(
            job_id=job_id,
            status=metadata.status.value,
            message="Pipeline already running"
        )
    
    # Update status
    metadata.update_status(JobStatus.PREPROCESS)
    await storage.save_metadata(metadata.model_dump())
    
    # Start pipeline in background
    background_tasks.add_task(run_pipeline_background, job_id)
    
    return RunPipelineResponse(
        job_id=job_id,
        status="processing",
        message="Pipeline started. Check /status/{job_id} for progress."
    )


@router.post("/scale", response_model=RunPipelineResponse)
async def submit_scale_calibration(
    request: ScaleCalibrationRequest,
    background_tasks: BackgroundTasks
):
    """
    Submit user scale calibration and resume pipeline.
    
    Call this when the pipeline is waiting for user scale input.
    """
    job_id = request.job_id
    storage = JobStorage(job_id)
    
    # Check job exists
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    metadata = JobMetadata(**metadata_dict)
    
    # Check job is awaiting input
    if metadata.status != JobStatus.AWAITING_INPUT:
        raise HTTPException(
            status_code=400,
            detail=f"Job is not awaiting input. Current status: {metadata.status.value}"
        )
    
    # Resume pipeline with user input
    user_input = {
        "point1": request.point1,
        "point2": request.point2,
        "distance": request.distance,
        "unit": request.unit,
    }
    
    def resume_background():
        try:
            resume_pipeline_with_input(job_id, user_input)
        except Exception as e:
            storage = JobStorage(job_id)
            metadata_dict = storage.load_metadata_sync()
            if metadata_dict:
                metadata_dict["status"] = JobStatus.FAILED.value
                metadata_dict["error"] = str(e)
                storage.save_metadata_sync(metadata_dict)
    
    background_tasks.add_task(resume_background)
    
    return RunPipelineResponse(
        job_id=job_id,
        status="processing",
        message="Scale calibration received. Resuming pipeline."
    )


@router.post("/retry/{job_id}", response_model=RunPipelineResponse)
async def retry_pipeline(
    job_id: str,
    background_tasks: BackgroundTasks
):
    """
    Retry a failed job.
    """
    storage = JobStorage(job_id)
    
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    metadata = JobMetadata(**metadata_dict)
    
    if metadata.status not in [JobStatus.FAILED, JobStatus.NEEDS_REVIEW]:
        raise HTTPException(
            status_code=400,
            detail=f"Job cannot be retried. Current status: {metadata.status.value}"
        )
    
    # Reset status
    metadata.update_status(JobStatus.PENDING)
    metadata.steps = []
    metadata.error = None
    await storage.save_metadata(metadata.model_dump())
    
    # Start pipeline
    background_tasks.add_task(run_pipeline_background, job_id)
    
    return RunPipelineResponse(
        job_id=job_id,
        status="processing",
        message="Pipeline retry started."
    )
