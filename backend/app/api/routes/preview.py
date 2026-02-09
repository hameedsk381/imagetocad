"""Preview image endpoints."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ...core.storage import JobStorage

router = APIRouter(prefix="/preview", tags=["Preview"])


@router.get("/{job_id}")
async def get_preview(job_id: str):
    """
    Get the preview image for a job.
    """
    storage = JobStorage(job_id)
    
    if not storage.preview_path.exists():
        raise HTTPException(status_code=404, detail="Preview not found")
    
    return FileResponse(
        path=storage.preview_path,
        media_type="image/png",
    )


@router.get("/{job_id}/preprocessed")
async def get_preprocessed(job_id: str):
    """
    Get the preprocessed image for a job.
    """
    storage = JobStorage(job_id)
    
    if not storage.preprocessed_path.exists():
        raise HTTPException(status_code=404, detail="Preprocessed image not found")
    
    return FileResponse(
        path=storage.preprocessed_path,
        media_type="image/png",
    )


@router.get("/{job_id}/original")
async def get_original(job_id: str):
    """
    Get the original uploaded file for a job.
    """
    storage = JobStorage(job_id)
    
    input_path = storage.input_path
    if not input_path or not input_path.exists():
        raise HTTPException(status_code=404, detail="Original file not found")
    
    # Determine media type
    ext = input_path.suffix.lower()
    media_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".pdf": "application/pdf",
    }
    
    return FileResponse(
        path=input_path,
        media_type=media_types.get(ext, "application/octet-stream"),
    )
