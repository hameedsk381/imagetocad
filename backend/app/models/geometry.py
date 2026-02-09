"""Geometry models for extracted and vectorized features."""

from typing import Optional
from pydantic import BaseModel, Field


class Point(BaseModel):
    """2D point."""
    x: float
    y: float
    
    def to_list(self) -> list[float]:
        return [self.x, self.y]
    
    @classmethod
    def from_list(cls, coords: list[float]) -> "Point":
        return cls(x=coords[0], y=coords[1])


class BoundingBox(BaseModel):
    """Axis-aligned bounding box."""
    x1: float
    y1: float
    x2: float
    y2: float
    
    @property
    def width(self) -> float:
        return abs(self.x2 - self.x1)
    
    @property
    def height(self) -> float:
        return abs(self.y2 - self.y1)
    
    @property
    def center(self) -> Point:
        return Point(x=(self.x1 + self.x2) / 2, y=(self.y1 + self.y2) / 2)
    
    def to_list(self) -> list[float]:
        return [self.x1, self.y1, self.x2, self.y2]


class Wall(BaseModel):
    """Detected wall segment."""
    id: str
    polyline: list[list[float]]  # [[x,y], ...]
    thickness: Optional[float] = None
    confidence: float = 0.0
    layer: str = "A-WALL"


class Door(BaseModel):
    """Detected door."""
    id: str
    bbox: list[float]  # [x1, y1, x2, y2]
    swing: Optional[str] = None  # left, right, double, sliding
    width: Optional[float] = None
    confidence: float = 0.0
    connected_wall_id: Optional[str] = None
    layer: str = "A-DOOR"


class Window(BaseModel):
    """Detected window."""
    id: str
    bbox: list[float]  # [x1, y1, x2, y2]
    width: Optional[float] = None
    confidence: float = 0.0
    connected_wall_id: Optional[str] = None
    layer: str = "A-WINDOW"


class TextLabel(BaseModel):
    """Detected text label."""
    id: str
    text: str
    bbox: list[float]  # [x1, y1, x2, y2]
    confidence: float = 0.0
    font_size: Optional[float] = None
    layer: str = "A-TEXT"


class Dimension(BaseModel):
    """Detected dimension/measurement."""
    id: str
    raw: str  # Original text, e.g., "74'-7\""
    value_inches: Optional[float] = None  # Parsed value in inches
    value_mm: Optional[float] = None  # Parsed value in mm
    bbox: list[float]  # [x1, y1, x2, y2]
    start_point: Optional[list[float]] = None
    end_point: Optional[list[float]] = None
    confidence: float = 0.0
    layer: str = "A-DIM"


class Stair(BaseModel):
    """Detected staircase."""
    id: str
    bbox: list[float]  # [x1, y1, x2, y2]
    direction: Optional[str] = None  # up, down
    step_count: Optional[int] = None
    confidence: float = 0.0
    layer: str = "A-STAIR"


class ExtractedFeatures(BaseModel):
    """All extracted features from the floor plan."""
    walls: list[Wall] = Field(default_factory=list)
    doors: list[Door] = Field(default_factory=list)
    windows: list[Window] = Field(default_factory=list)
    texts: list[TextLabel] = Field(default_factory=list)
    dimensions: list[Dimension] = Field(default_factory=list)
    stairs: list[Stair] = Field(default_factory=list)
    
    # Image dimensions
    image_width: int = 0
    image_height: int = 0
    
    # Extraction metadata
    extraction_method: str = "unknown"
    overall_confidence: float = 0.0
    
    def get_counts(self) -> dict[str, int]:
        """Get counts of each feature type."""
        return {
            "walls": len(self.walls),
            "doors": len(self.doors),
            "windows": len(self.windows),
            "texts": len(self.texts),
            "dimensions": len(self.dimensions),
            "stairs": len(self.stairs),
        }
    
    def get_average_confidence(self) -> float:
        """Calculate average confidence across all features."""
        all_confidences = []
        for wall in self.walls:
            all_confidences.append(wall.confidence)
        for door in self.doors:
            all_confidences.append(door.confidence)
        for window in self.windows:
            all_confidences.append(window.confidence)
        for text in self.texts:
            all_confidences.append(text.confidence)
        for dim in self.dimensions:
            all_confidences.append(dim.confidence)
        
        if not all_confidences:
            return 0.0
        return sum(all_confidences) / len(all_confidences)


class VectorizedGeometry(BaseModel):
    """Vectorized and cleaned geometry ready for CAD export."""
    walls: list[Wall] = Field(default_factory=list)
    doors: list[Door] = Field(default_factory=list)
    windows: list[Window] = Field(default_factory=list)
    texts: list[TextLabel] = Field(default_factory=list)
    dimensions: list[Dimension] = Field(default_factory=list)
    stairs: list[Stair] = Field(default_factory=list)
    
    # Scaling applied
    scale_factor: float = 1.0
    unit: str = "feet"
    
    # Cleanup stats
    segments_merged: int = 0
    gaps_closed: int = 0
    duplicates_removed: int = 0
    tiny_segments_removed: int = 0
    endpoints_snapped: int = 0


class CADLayer(BaseModel):
    """CAD layer definition."""
    name: str
    color: int  # AutoCAD color index
    linetype: str = "CONTINUOUS"
    lineweight: int = 25  # 0.25mm default


# Standard CAD layers
STANDARD_LAYERS = [
    CADLayer(name="A-WALL", color=7, lineweight=35),      # White, 0.35mm
    CADLayer(name="A-DOOR", color=1, lineweight=25),      # Red
    CADLayer(name="A-WINDOW", color=5, lineweight=25),    # Blue
    CADLayer(name="A-TEXT", color=2, lineweight=18),      # Yellow
    CADLayer(name="A-DIM", color=3, lineweight=18),       # Green
    CADLayer(name="A-STAIR", color=6, lineweight=25),     # Magenta
]
