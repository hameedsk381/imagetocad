"""File upload endpoint."""

import uuid
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel

from ...core.config import settings
from ...core.storage import JobStorage
from ...models.job import JobMetadata, JobStatus, InputType, JobCreateResponse
from ...services.image_processor import ImagePreprocessor

router = APIRouter(prefix="/upload", tags=["Upload"])


class UploadResponse(BaseModel):
    """Response for successful upload."""
    job_id: str
    filename: str
    file_size: int
    input_type: str
    preview_url: str
    message: str


@router.post("", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """
    Upload a floor plan image or PDF.
    
    Supported formats: JPG, JPEG, PNG, PDF
    Maximum file size: 50MB
    """
    # Validate file extension
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    ext = Path(file.filename).suffix.lower().lstrip(".")
    if ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(settings.allowed_extensions)}"
        )
    
    # Check file size
    file.file.seek(0, 2)  # Seek to end
    file_size = file.file.tell()
    file.file.seek(0)  # Reset
    
    max_size = settings.max_file_size_mb * 1024 * 1024
    if file_size > max_size:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {settings.max_file_size_mb}MB"
        )
    
    # Generate job ID
    job_id = str(uuid.uuid4())
    
    # Create storage
    storage = JobStorage(job_id)
    storage.ensure_dirs()
    
    # Save uploaded file
    input_path = storage.job_dir / f"input.{ext}"
    with open(input_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    # Detect input type
    processor = ImagePreprocessor()
    input_type_str = processor.detect_input_type(input_path)
    
    try:
        input_type = InputType(input_type_str)
    except ValueError:
        input_type = InputType.UNKNOWN
    
    # Create initial preview from original
    try:
        image = processor.load_image(input_path)
        processor.create_preview(image, storage.preview_path)
    except Exception as e:
        # Preview creation failed, will be created during preprocessing
        pass
    
    # Create job metadata
    metadata = JobMetadata(
        job_id=job_id,
        filename=file.filename,
        file_size_bytes=file_size,
        input_type=input_type,
        status=JobStatus.PENDING,
        created_at=datetime.utcnow(),
    )
    
    # Save metadata
    await storage.save_metadata(metadata.model_dump())
    
    return UploadResponse(
        job_id=job_id,
        filename=file.filename,
        file_size=file_size,
        input_type=input_type.value,
        preview_url=f"/api/preview/{job_id}",
        message="File uploaded successfully. Ready to process.",
    )


@router.get("/limits")
async def get_upload_limits():
    """Get upload limits and allowed file types."""
    return {
        "max_file_size_mb": settings.max_file_size_mb,
        "allowed_extensions": settings.allowed_extensions,
    }
