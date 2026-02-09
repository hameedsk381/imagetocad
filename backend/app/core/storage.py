"""File storage utilities for job files."""

import json
import shutil
from pathlib import Path
from typing import Any, Optional
from datetime import datetime
import aiofiles

from .config import settings


class JobStorage:
    """Manages file storage for a specific job."""
    
    def __init__(self, job_id: str):
        self.job_id = job_id
        self.job_dir = settings.upload_dir / job_id
        self.artifacts_dir = self.job_dir / "artifacts"
        self.output_dir = settings.output_dir / job_id
    
    def ensure_dirs(self) -> None:
        """Create job directories."""
        self.job_dir.mkdir(parents=True, exist_ok=True)
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    @property
    def input_path(self) -> Optional[Path]:
        """Get the input file path (first file in job dir)."""
        if not self.job_dir.exists():
            return None
        files = list(self.job_dir.glob("input.*"))
        return files[0] if files else None
    
    @property
    def preview_path(self) -> Path:
        """Path for preview image."""
        return self.job_dir / "preview.png"
    
    @property
    def preprocessed_path(self) -> Path:
        """Path for preprocessed image."""
        return self.artifacts_dir / "preprocessed.png"
    
    @property
    def extracted_json_path(self) -> Path:
        """Path for extracted features JSON."""
        return self.artifacts_dir / "detected_objects.json"
    
    @property
    def vectorized_json_path(self) -> Path:
        """Path for vectorized geometry JSON."""
        return self.artifacts_dir / "vectorized_geometry.json"
    
    @property
    def walls_mask_path(self) -> Path:
        """Path for wall mask image."""
        return self.artifacts_dir / "walls_mask.png"
    
    @property
    def ocr_results_path(self) -> Path:
        """Path for OCR results JSON."""
        return self.artifacts_dir / "ocr_results.json"
    
    @property
    def validation_report_path(self) -> Path:
        """Path for validation report JSON."""
        return self.artifacts_dir / "validation_report.json"
    
    @property
    def dxf_path(self) -> Path:
        """Path for output DXF file."""
        return self.output_dir / "output.dxf"
    
    @property
    def report_path(self) -> Path:
        """Path for conversion report JSON."""
        return self.output_dir / "report.json"
    
    @property
    def metadata_path(self) -> Path:
        """Path for job metadata JSON."""
        return self.job_dir / "metadata.json"
    
    async def save_metadata(self, metadata: dict[str, Any]) -> None:
        """Save job metadata to JSON file."""
        metadata["updated_at"] = datetime.utcnow().isoformat()
        async with aiofiles.open(self.metadata_path, "w") as f:
            await f.write(json.dumps(metadata, indent=2, default=str))
    
    async def load_metadata(self) -> Optional[dict[str, Any]]:
        """Load job metadata from JSON file."""
        if not self.metadata_path.exists():
            return None
        async with aiofiles.open(self.metadata_path, "r") as f:
            content = await f.read()
            return json.loads(content)
    
    def load_metadata_sync(self) -> Optional[dict[str, Any]]:
        """Load job metadata synchronously."""
        if not self.metadata_path.exists():
            return None
        with open(self.metadata_path, "r") as f:
            return json.load(f)
    
    def save_metadata_sync(self, metadata: dict[str, Any]) -> None:
        """Save job metadata synchronously."""
        metadata["updated_at"] = datetime.utcnow().isoformat()
        with open(self.metadata_path, "w") as f:
            json.dump(metadata, f, indent=2, default=str)
    
    async def save_json(self, path: Path, data: dict[str, Any]) -> None:
        """Save data to JSON file."""
        async with aiofiles.open(path, "w") as f:
            await f.write(json.dumps(data, indent=2, default=str))
    
    async def load_json(self, path: Path) -> Optional[dict[str, Any]]:
        """Load data from JSON file."""
        if not path.exists():
            return None
        async with aiofiles.open(path, "r") as f:
            content = await f.read()
            return json.loads(content)
    
    def load_json_sync(self, path: Path) -> Optional[dict[str, Any]]:
        """Load data from JSON file synchronously."""
        if not path.exists():
            return None
        with open(path, "r") as f:
            return json.load(f)
    
    def save_json_sync(self, path: Path, data: dict[str, Any]) -> None:
        """Save data to JSON file synchronously."""
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)
    
    def cleanup(self) -> None:
        """Remove all job files."""
        if self.job_dir.exists():
            shutil.rmtree(self.job_dir)
        if self.output_dir.exists():
            shutil.rmtree(self.output_dir)


def get_job_storage(job_id: str) -> JobStorage:
    """Factory function to get JobStorage instance."""
    return JobStorage(job_id)
