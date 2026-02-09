"""CAD Builder service.

Generates DXF files from vectorized geometry using ezdxf.
"""

from pathlib import Path
from typing import List, Optional
import ezdxf
from ezdxf.document import Drawing
from ezdxf.enums import TextEntityAlignment

from ..models.geometry import (
    Wall, Door, Window, TextLabel, Dimension, Stair,
    VectorizedGeometry, STANDARD_LAYERS, CADLayer
)
from ..models.job import ScaleInfo


class CADBuilder:
    """Builds CAD files from vectorized geometry."""
    
    def __init__(self):
        self.logs: list[str] = []
        self.doc: Optional[Drawing] = None
        self.msp = None
        self.scale_factor: float = 1.0
        self.unit: str = "feet"
    
    def log(self, message: str) -> None:
        """Add a log message."""
        self.logs.append(message)
    
    def create_dxf(
        self,
        geometry: VectorizedGeometry,
        scale_info: Optional[ScaleInfo] = None,
        output_path: Optional[Path] = None
    ) -> Drawing:
        """Create a DXF document from vectorized geometry."""
        self.log("Creating DXF document...")
        
        # Create new DXF document (AutoCAD 2018 format for compatibility)
        self.doc = ezdxf.new("R2018")
        self.msp = self.doc.modelspace()
        
        # Set up units and scale
        if scale_info:
            self.scale_factor = scale_info.scale_factor
            self.unit = scale_info.unit
            
            # Set drawing units
            if self.unit == "meters":
                self.doc.header["$INSUNITS"] = 6  # Meters
            else:
                self.doc.header["$INSUNITS"] = 2  # Feet
        
        self.log(f"Scale: 1 drawing unit = {self.scale_factor:.4f} pixels")
        
        # Create layers
        self._create_layers()
        
        # Add entities
        self._add_walls(geometry.walls)
        self._add_doors(geometry.doors)
        self._add_windows(geometry.windows)
        self._add_text(geometry.texts)
        self._add_dimensions(geometry.dimensions)
        self._add_stairs(geometry.stairs)
        
        # Save if path provided
        if output_path:
            self.doc.saveas(str(output_path))
            self.log(f"Saved DXF to {output_path}")
        
        return self.doc
    
    def _create_layers(self) -> None:
        """Create standard CAD layers."""
        for layer in STANDARD_LAYERS:
            self.doc.layers.add(
                layer.name,
                color=layer.color,
                linetype=layer.linetype,
            )
            self.log(f"Created layer: {layer.name}")
    
    def _px_to_cad(self, px_value: float) -> float:
        """Convert pixel value to CAD units."""
        if self.scale_factor > 0:
            return px_value / self.scale_factor
        return px_value
    
    def _transform_point(self, point: List[float]) -> tuple:
        """Transform a point from pixel to CAD coordinates."""
        x = self._px_to_cad(point[0])
        # Flip Y axis (image Y is top-down, CAD Y is bottom-up)
        y = self._px_to_cad(-point[1])
        return (x, y)
    
    def _add_walls(self, walls: List[Wall]) -> None:
        """Add wall polylines to DXF."""
        count = 0
        for wall in walls:
            try:
                points = [self._transform_point(p) for p in wall.polyline]
                
                if len(points) >= 2:
                    self.msp.add_lwpolyline(
                        points,
                        dxfattribs={
                            "layer": wall.layer,
                            "lineweight": 35,  # 0.35mm
                        }
                    )
                    count += 1
            except Exception as e:
                self.log(f"Warning: Failed to add wall {wall.id}: {e}")
        
        self.log(f"Added {count} walls to DXF")
    
    def _add_doors(self, doors: List[Door]) -> None:
        """Add door symbols to DXF."""
        count = 0
        for door in doors:
            try:
                bbox = door.bbox
                
                # Convert bbox
                p1 = self._transform_point([bbox[0], bbox[1]])
                p2 = self._transform_point([bbox[2], bbox[3]])
                
                # Door opening line
                width = abs(p2[0] - p1[0])
                height = abs(p2[1] - p1[1])
                
                if door.swing == "left":
                    # Arc swing left
                    center = (p1[0], p1[1])
                    radius = max(width, height)
                    self.msp.add_arc(
                        center=center,
                        radius=radius,
                        start_angle=0,
                        end_angle=90,
                        dxfattribs={"layer": door.layer}
                    )
                elif door.swing == "right":
                    # Arc swing right
                    center = (p2[0], p1[1])
                    radius = max(width, height)
                    self.msp.add_arc(
                        center=center,
                        radius=radius,
                        start_angle=90,
                        end_angle=180,
                        dxfattribs={"layer": door.layer}
                    )
                else:
                    # Simple rectangle for unknown swing
                    points = [
                        p1,
                        (p2[0], p1[1]),
                        p2,
                        (p1[0], p2[1]),
                        p1,
                    ]
                    self.msp.add_lwpolyline(
                        points,
                        dxfattribs={"layer": door.layer}
                    )
                
                # Door leaf line
                self.msp.add_line(
                    p1,
                    (p2[0], p1[1]),
                    dxfattribs={"layer": door.layer}
                )
                
                count += 1
            except Exception as e:
                self.log(f"Warning: Failed to add door {door.id}: {e}")
        
        self.log(f"Added {count} doors to DXF")
    
    def _add_windows(self, windows: List[Window]) -> None:
        """Add window symbols to DXF."""
        count = 0
        for window in windows:
            try:
                bbox = window.bbox
                
                p1 = self._transform_point([bbox[0], bbox[1]])
                p2 = self._transform_point([bbox[2], bbox[3]])
                
                # Window as rectangle with center line
                points = [
                    p1,
                    (p2[0], p1[1]),
                    p2,
                    (p1[0], p2[1]),
                    p1,
                ]
                self.msp.add_lwpolyline(
                    points,
                    dxfattribs={"layer": window.layer}
                )
                
                # Center line
                mid_y = (p1[1] + p2[1]) / 2
                self.msp.add_line(
                    (p1[0], mid_y),
                    (p2[0], mid_y),
                    dxfattribs={"layer": window.layer}
                )
                
                count += 1
            except Exception as e:
                self.log(f"Warning: Failed to add window {window.id}: {e}")
        
        self.log(f"Added {count} windows to DXF")
    
    def _add_text(self, texts: List[TextLabel]) -> None:
        """Add text labels to DXF."""
        count = 0
        for text in texts:
            try:
                if text.text in ["[detected]", "[merged]"]:
                    continue
                
                bbox = text.bbox
                center = self._transform_point([
                    (bbox[0] + bbox[2]) / 2,
                    (bbox[1] + bbox[3]) / 2
                ])
                
                # Calculate text height from bbox
                height = abs(self._px_to_cad(bbox[3] - bbox[1]))
                height = max(height, 0.1)  # Minimum height
                
                self.msp.add_text(
                    text.text,
                    dxfattribs={
                        "layer": text.layer,
                        "height": height,
                        "insert": center,
                    }
                )
                
                count += 1
            except Exception as e:
                self.log(f"Warning: Failed to add text {text.id}: {e}")
        
        self.log(f"Added {count} text labels to DXF")
    
    def _add_dimensions(self, dimensions: List[Dimension]) -> None:
        """Add dimension entities to DXF."""
        count = 0
        for dim in dimensions:
            try:
                if dim.raw in ["[detected]"]:
                    continue
                
                bbox = dim.bbox
                
                if dim.start_point and dim.end_point:
                    p1 = self._transform_point(dim.start_point)
                    p2 = self._transform_point(dim.end_point)
                    
                    # Add linear dimension
                    self.msp.add_linear_dim(
                        base=p1,
                        p1=p1,
                        p2=p2,
                        dimstyle="Standard",
                        dxfattribs={"layer": dim.layer}
                    ).render()
                else:
                    # Add as text annotation
                    center = self._transform_point([
                        (bbox[0] + bbox[2]) / 2,
                        (bbox[1] + bbox[3]) / 2
                    ])
                    
                    height = abs(self._px_to_cad(bbox[3] - bbox[1]))
                    height = max(height, 0.1)
                    
                    self.msp.add_text(
                        dim.raw,
                        dxfattribs={
                            "layer": dim.layer,
                            "height": height,
                            "insert": center,
                        }
                    )
                
                count += 1
            except Exception as e:
                self.log(f"Warning: Failed to add dimension {dim.id}: {e}")
        
        self.log(f"Added {count} dimensions to DXF")
    
    def _add_stairs(self, stairs: List[Stair]) -> None:
        """Add stair symbols to DXF."""
        count = 0
        for stair in stairs:
            try:
                bbox = stair.bbox
                
                p1 = self._transform_point([bbox[0], bbox[1]])
                p2 = self._transform_point([bbox[2], bbox[3]])
                
                # Stair outline
                points = [
                    p1,
                    (p2[0], p1[1]),
                    p2,
                    (p1[0], p2[1]),
                    p1,
                ]
                self.msp.add_lwpolyline(
                    points,
                    dxfattribs={"layer": stair.layer}
                )
                
                # Add step lines
                step_count = stair.step_count or 10
                step_height = (p2[1] - p1[1]) / step_count
                
                for i in range(1, step_count):
                    y = p1[1] + i * step_height
                    self.msp.add_line(
                        (p1[0], y),
                        (p2[0], y),
                        dxfattribs={"layer": stair.layer}
                    )
                
                # Direction arrow
                arrow_y = (p1[1] + p2[1]) / 2
                arrow_start = ((p1[0] + p2[0]) / 2, p1[1])
                arrow_end = ((p1[0] + p2[0]) / 2, p2[1])
                
                self.msp.add_line(
                    arrow_start,
                    arrow_end,
                    dxfattribs={"layer": stair.layer}
                )
                
                count += 1
            except Exception as e:
                self.log(f"Warning: Failed to add stair {stair.id}: {e}")
        
        self.log(f"Added {count} stairs to DXF")


def build_cad(
    geometry_dict: dict,
    scale_info_dict: dict,
    output_path: Path
) -> dict:
    """Main CAD building function."""
    geometry = VectorizedGeometry(**geometry_dict)
    scale_info = ScaleInfo(**scale_info_dict) if scale_info_dict else None
    
    builder = CADBuilder()
    doc = builder.create_dxf(geometry, scale_info, output_path)
    
    # Count entities per layer
    entity_counts = {}
    for entity in doc.modelspace():
        layer = entity.dxf.layer
        entity_counts[layer] = entity_counts.get(layer, 0) + 1
    
    return {
        "output_path": str(output_path),
        "entity_counts": entity_counts,
        "logs": builder.logs,
    }
