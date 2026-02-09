"""File download endpoints."""

from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from ...core.storage import JobStorage
from ...models.job import JobMetadata, JobStatus

router = APIRouter(prefix="/download", tags=["Download"])


@router.get("/{job_id}")
async def download_dxf(job_id: str, format: str = "dxf"):
    """
    Download the generated CAD file.
    
    Formats:
    - dxf: AutoCAD DXF format (default)
    - dwg: AutoCAD DWG format (if available)
    """
    storage = JobStorage(job_id)
    
    # Check job exists
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    metadata = JobMetadata(**metadata_dict)
    
    # Check job is complete
    if metadata.status not in [JobStatus.COMPLETED, JobStatus.NEEDS_REVIEW]:
        raise HTTPException(
            status_code=400,
            detail=f"Job not complete. Current status: {metadata.status.value}"
        )
    
    if format.lower() == "dxf":
        if not storage.dxf_path.exists():
            raise HTTPException(status_code=404, detail="DXF file not found")
        
        # Generate filename
        original_name = Path(metadata.filename).stem
        download_name = f"{original_name}_plan2cad.dxf"
        
        return FileResponse(
            path=storage.dxf_path,
            filename=download_name,
            media_type="application/dxf",
        )
    
    elif format.lower() == "dwg":
        # DWG conversion not implemented
        raise HTTPException(
            status_code=501,
            detail="DWG format not yet implemented. Please download as DXF."
        )
    
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format: {format}. Supported: dxf, dwg"
        )


@router.get("/{job_id}/report")
async def download_report(job_id: str):
    """
    Download the conversion report as JSON.
    """
    storage = JobStorage(job_id)
    
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    report = await storage.load_json(storage.report_path)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    return report
