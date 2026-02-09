"""Job status endpoints."""

from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...core.config import settings
from ...core.storage import JobStorage
from ...models.job import JobMetadata, JobStatus, JobStatusResponse, PipelineStep

router = APIRouter(prefix="/status", tags=["Status"])


class JobListItem(BaseModel):
    """Job item for list view."""
    job_id: str
    filename: str
    status: str
    created_at: str
    input_type: str
    preview_url: Optional[str] = None


class JobListResponse(BaseModel):
    """Response for job list."""
    jobs: List[JobListItem]
    total: int


def calculate_progress(metadata: JobMetadata) -> float:
    """Calculate progress percentage based on status and steps."""
    status_weights = {
        JobStatus.PENDING: 0,
        JobStatus.UPLOADING: 5,
        JobStatus.PREPROCESS: 15,
        JobStatus.DETECT: 25,
        JobStatus.OCR: 35,
        JobStatus.VECTORIZE: 50,
        JobStatus.SCALE: 60,
        JobStatus.BUILD_DXF: 75,
        JobStatus.VALIDATE: 85,
        JobStatus.REPAIR: 90,
        JobStatus.FINAL_EXPORT: 95,
        JobStatus.AWAITING_INPUT: 60,
        JobStatus.COMPLETED: 100,
        JobStatus.FAILED: 0,
        JobStatus.NEEDS_REVIEW: 95,
    }
    
    return status_weights.get(metadata.status, 0)


@router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """
    Get the current status of a job.
    
    Returns pipeline progress, current step, and any errors.
    """
    storage = JobStorage(job_id)
    
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    metadata = JobMetadata(**metadata_dict)
    
    # Calculate progress
    progress = calculate_progress(metadata)
    
    # Build response
    response = JobStatusResponse(
        job_id=job_id,
        status=metadata.status,
        current_step=metadata.current_step,
        steps=metadata.steps,
        progress_percent=progress,
        error=metadata.error,
        needs_user_input=metadata.status == JobStatus.AWAITING_INPUT,
        user_input_type="scale" if metadata.status == JobStatus.AWAITING_INPUT else None,
        preview_url=f"/api/preview/{job_id}" if storage.preview_path.exists() else None,
        download_url=f"/api/download/{job_id}" if metadata.status == JobStatus.COMPLETED else None,
    )
    
    return response


@router.get("/{job_id}/detail")
async def get_job_detail(job_id: str):
    """
    Get full job details including all metadata.
    """
    storage = JobStorage(job_id)
    
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Load additional data
    extracted = await storage.load_json(storage.extracted_json_path)
    vectorized = await storage.load_json(storage.vectorized_json_path)
    report = await storage.load_json(storage.report_path)
    
    return {
        "metadata": metadata_dict,
        "has_extracted_data": extracted is not None,
        "has_vectorized_data": vectorized is not None,
        "has_report": report is not None,
        "report": report,
        "preview_url": f"/api/preview/{job_id}" if storage.preview_path.exists() else None,
        "preprocessed_url": f"/api/preview/{job_id}/preprocessed" if storage.preprocessed_path.exists() else None,
    }


@router.get("/{job_id}/logs")
async def get_job_logs(job_id: str):
    """
    Get all logs for a job.
    """
    storage = JobStorage(job_id)
    
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    metadata = JobMetadata(**metadata_dict)
    
    # Collect all logs from steps
    all_logs = []
    for step in metadata.steps:
        for log in step.logs:
            all_logs.append({
                "step": step.name,
                "message": log,
            })
    
    return {
        "job_id": job_id,
        "logs": all_logs,
    }


@router.get("/{job_id}/geometry")
async def get_job_geometry(job_id: str):
    """
    Get the extracted/vectorized geometry for a job.
    
    Used by the frontend to overlay geometry on the preview.
    """
    storage = JobStorage(job_id)
    
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Prefer vectorized, fallback to extracted
    geometry = await storage.load_json(storage.vectorized_json_path)
    if not geometry:
        geometry = await storage.load_json(storage.extracted_json_path)
    
    if not geometry:
        return {"geometry": None, "message": "No geometry data available yet"}
    
    return {"geometry": geometry}


@router.get("", response_model=JobListResponse)
async def list_jobs(limit: int = 50, offset: int = 0):
    """
    List all jobs.
    
    Returns jobs sorted by creation date (newest first).
    """
    jobs = []
    
    # Scan upload directory for jobs
    if settings.upload_dir.exists():
        job_dirs = sorted(
            settings.upload_dir.iterdir(),
            key=lambda d: d.stat().st_mtime,
            reverse=True
        )
        
        for job_dir in job_dirs[offset:offset + limit]:
            if not job_dir.is_dir():
                continue
            
            job_id = job_dir.name
            storage = JobStorage(job_id)
            
            metadata_dict = storage.load_metadata_sync()
            if not metadata_dict:
                continue
            
            jobs.append(JobListItem(
                job_id=job_id,
                filename=metadata_dict.get("filename", "unknown"),
                status=metadata_dict.get("status", "unknown"),
                created_at=metadata_dict.get("created_at", ""),
                input_type=metadata_dict.get("input_type", "unknown"),
                preview_url=f"/api/preview/{job_id}" if storage.preview_path.exists() else None,
            ))
    
    return JobListResponse(
        jobs=jobs,
        total=len(jobs),
    )


@router.delete("/{job_id}")
async def delete_job(job_id: str):
    """
    Delete a job and all its files.
    """
    storage = JobStorage(job_id)
    
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Delete all files
    storage.cleanup()
    
    return {"message": f"Job {job_id} deleted successfully"}
