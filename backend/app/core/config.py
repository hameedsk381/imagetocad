"""Application configuration using pydantic-settings."""

from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )
    
    # API Settings
    api_title: str = "Plan2CAD AI"
    api_version: str = "1.0.0"
    api_description: str = "Convert floor plan images to CAD-ready DXF files"
    debug: bool = False
    
    # CORS
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    
    # File Storage
    upload_dir: Path = Path("./storage/uploads")
    output_dir: Path = Path("./storage/outputs")
    max_file_size_mb: int = 50
    allowed_extensions: list[str] = ["jpg", "jpeg", "png", "pdf"]
    
    # Redis / Job Queue
    redis_url: str = "redis://localhost:6379/0"
    job_timeout_seconds: int = 600  # 10 minutes
    
    # Groq
    groq_api_key: Optional[str] = None
    groq_model: str = "llama-3.3-70b-versatile"
    
    # OpenAI
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o"
    
    # Anthropic
    anthropic_api_key: Optional[str] = None
    anthropic_model: str = "claude-3-5-sonnet-20240620"
    
    # Workflow
    use_multi_agent: bool = True
    
    # Processing
    max_qa_iterations: int = 3
    gap_tolerance_px: float = 5.0
    min_segment_length_px: float = 3.0
    orthogonal_snap_degrees: float = 5.0
    
    def ensure_directories(self) -> None:
        """Create storage directories if they don't exist."""
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()
