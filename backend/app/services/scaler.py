"""Scale calibration service.

Handles automatic scale detection from dimensions and user-provided calibration.
"""

import re
from typing import Optional, Tuple, List
import numpy as np

from ..models.geometry import ExtractedFeatures, Dimension
from ..models.job import ScaleInfo


class ScaleCalibrator:
    """Handles scale calibration for floor plans."""
    
    def __init__(self):
        self.logs: list[str] = []
    
    def log(self, message: str) -> None:
        """Add a log message."""
        self.logs.append(message)
    
    def auto_detect_scale(self, features: ExtractedFeatures) -> ScaleInfo:
        """Attempt to automatically detect scale from dimension annotations."""
        self.log("Attempting auto-scale detection...")
        
        if not features.dimensions:
            self.log("No dimensions found for auto-scaling")
            return ScaleInfo(
                method="failed",
                scale_factor=1.0,
                confidence=0.0,
            )
        
        # Parse dimensions and try to find the best one
        parsed_dims = []
        for dim in features.dimensions:
            parsed = self._parse_dimension(dim.raw)
            if parsed:
                value, unit = parsed
                # Calculate pixel length if we have start/end points
                if dim.start_point and dim.end_point:
                    px_length = np.sqrt(
                        (dim.end_point[0] - dim.start_point[0])**2 +
                        (dim.end_point[1] - dim.start_point[1])**2
                    )
                else:
                    # Estimate from bbox
                    bbox = dim.bbox
                    px_length = max(bbox[2] - bbox[0], bbox[3] - bbox[1])
                
                parsed_dims.append({
                    "dimension": dim,
                    "value": value,
                    "unit": unit,
                    "px_length": px_length,
                    "confidence": dim.confidence,
                })
        
        if not parsed_dims:
            self.log("Could not parse any dimensions")
            return ScaleInfo(
                method="failed",
                scale_factor=1.0,
                confidence=0.0,
            )
        
        # Use the highest confidence dimension
        best = max(parsed_dims, key=lambda d: d["confidence"])
        
        # Calculate scale factor (pixels per real-world unit)
        if best["px_length"] > 0 and best["value"] > 0:
            scale_factor = best["px_length"] / best["value"]
            
            self.log(f"Auto-detected scale: {scale_factor:.4f} px per {best['unit']}")
            self.log(f"Reference dimension: {best['dimension'].raw}")
            
            return ScaleInfo(
                method="auto",
                scale_factor=scale_factor,
                unit=best["unit"],
                confidence=best["confidence"],
                reference_dimension=best["dimension"].raw,
            )
        
        return ScaleInfo(
            method="failed",
            scale_factor=1.0,
            confidence=0.0,
        )
    
    def calibrate_from_user_input(
        self,
        point1: List[float],
        point2: List[float],
        distance: float,
        unit: str = "feet"
    ) -> ScaleInfo:
        """Calculate scale from user-provided two-point calibration."""
        self.log("Calculating scale from user input...")
        
        # Calculate pixel distance
        px_distance = np.sqrt(
            (point2[0] - point1[0])**2 +
            (point2[1] - point1[1])**2
        )
        
        if px_distance == 0 or distance == 0:
            self.log("Invalid calibration points or distance")
            return ScaleInfo(
                method="user_input_failed",
                scale_factor=1.0,
                confidence=0.0,
            )
        
        scale_factor = px_distance / distance
        
        self.log(f"User calibration: {px_distance:.2f}px = {distance} {unit}")
        self.log(f"Scale factor: {scale_factor:.4f} px per {unit}")
        
        return ScaleInfo(
            method="user_input",
            scale_factor=scale_factor,
            unit=unit,
            confidence=1.0,  # User input assumed correct
            user_points=[point1, point2],
            user_distance=distance,
        )
    
    def _parse_dimension(self, raw: str) -> Optional[Tuple[float, str]]:
        """Parse a dimension string into value and unit."""
        if not raw or raw == "[detected]":
            return None
        
        # Imperial format: 12'-6" or 12'6" or 12'-6 1/2"
        imperial_pattern = r"(\d+)'[\-\s]*(\d+)?(?:\s*(\d+)/(\d+))?\s*\"?"
        match = re.match(imperial_pattern, raw)
        if match:
            feet = int(match.group(1))
            inches = int(match.group(2)) if match.group(2) else 0
            frac_num = int(match.group(3)) if match.group(3) else 0
            frac_den = int(match.group(4)) if match.group(4) else 1
            
            total_feet = feet + (inches + frac_num/frac_den) / 12
            return (total_feet, "feet")
        
        # Just feet: 12'
        feet_pattern = r"(\d+(?:\.\d+)?)\s*'"
        match = re.match(feet_pattern, raw)
        if match:
            return (float(match.group(1)), "feet")
        
        # Just inches: 6" or 6 1/2"
        inches_pattern = r"(\d+)(?:\s*(\d+)/(\d+))?\s*\""
        match = re.match(inches_pattern, raw)
        if match:
            inches = int(match.group(1))
            frac_num = int(match.group(2)) if match.group(2) else 0
            frac_den = int(match.group(3)) if match.group(3) else 1
            return ((inches + frac_num/frac_den) / 12, "feet")
        
        # Metric: 5000mm or 5m or 500cm
        metric_mm = re.match(r"(\d+(?:\.\d+)?)\s*mm", raw, re.IGNORECASE)
        if metric_mm:
            return (float(metric_mm.group(1)) / 1000, "meters")
        
        metric_cm = re.match(r"(\d+(?:\.\d+)?)\s*cm", raw, re.IGNORECASE)
        if metric_cm:
            return (float(metric_cm.group(1)) / 100, "meters")
        
        metric_m = re.match(r"(\d+(?:\.\d+)?)\s*m(?!m)", raw, re.IGNORECASE)
        if metric_m:
            return (float(metric_m.group(1)), "meters")
        
        # Plain number (assume feet)
        plain = re.match(r"(\d+(?:\.\d+)?)", raw)
        if plain:
            return (float(plain.group(1)), "feet")
        
        return None
    
    def apply_scale(
        self,
        geometry: dict,
        scale_info: ScaleInfo
    ) -> dict:
        """Apply scale factor to geometry."""
        if scale_info.scale_factor <= 0:
            return geometry
        
        factor = 1.0 / scale_info.scale_factor
        
        geometry["scale_factor"] = scale_info.scale_factor
        geometry["unit"] = scale_info.unit
        
        # Note: For CAD export, we'll apply the scale during DXF generation
        # Here we just store the scale info
        
        return geometry


def detect_scale(features_dict: dict) -> dict:
    """Main scale detection function."""
    features = ExtractedFeatures(**features_dict)
    
    calibrator = ScaleCalibrator()
    scale_info = calibrator.auto_detect_scale(features)
    
    return {
        "scale_info": scale_info.model_dump(),
        "logs": calibrator.logs,
    }


def calibrate_from_points(
    point1: List[float],
    point2: List[float],
    distance: float,
    unit: str
) -> dict:
    """User calibration function."""
    calibrator = ScaleCalibrator()
    scale_info = calibrator.calibrate_from_user_input(point1, point2, distance, unit)
    
    return {
        "scale_info": scale_info.model_dump(),
        "logs": calibrator.logs,
    }
