"""Feature extraction service.

Detects walls, doors, windows, text, and dimensions from preprocessed floor plans.
"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple, Optional
import uuid

from ..models.geometry import (
    Wall, Door, Window, TextLabel, Dimension, Stair, ExtractedFeatures
)


class FeatureExtractor:
    """Extracts architectural features from floor plan images."""
    
    def __init__(self):
        self.logs: list[str] = []
        self.image: Optional[np.ndarray] = None
        self.height: int = 0
        self.width: int = 0
    
    def log(self, message: str) -> None:
        """Add a log message."""
        self.logs.append(message)
    
    def load_image(self, path: Path) -> np.ndarray:
        """Load preprocessed image."""
        img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if img is None:
            raise ValueError(f"Could not load image: {path}")
        self.image = img
        self.height, self.width = img.shape[:2]
        return img
    
    def extract_all(self, image: np.ndarray) -> ExtractedFeatures:
        """Extract all features with accuracy-first focus."""
        self.image = image
        self.height, self.width = image.shape[:2]
        
        self.log("Starting neural feature extraction cycle...")
        
        # Step 1: Detect Wall Mask (Segmentation)
        wall_mask = self.detect_walls_mask()
        self.log("Wall segmentation mask generated")
        
        # Step 2: Detect Openings (Doors/Windows)
        doors, windows = self.detect_doors_windows()
        self.log(f"Detected {len(doors)} doors, {len(windows)} windows")
        
        # Step 3: Extract Text & Dimensions (OCR-ready)
        texts, dimensions = self.extract_dimensions_and_labels()
        self.log(f"Extracted {len(texts)} labels and {len(dimensions)} dimensions")
        
        # Step 4: Detect stairs (Optional)
        stairs = self.detect_stairs()
        
        features = ExtractedFeatures(
            walls=[], # Walls will be generated from mask in vectorizer
            doors=doors,
            windows=windows,
            texts=texts,
            dimensions=dimensions,
            stairs=stairs,
            image_width=self.width,
            image_height=self.height,
            extraction_method="segmentation_v2",
        )
        
        # Keep mask for vectorizer
        self.wall_mask = wall_mask
        
        features.overall_confidence = features.get_average_confidence()
        self.log(f"Feature Extraction Confidence: {features.overall_confidence:.2f}")
        
        return features

    def detect_walls_mask(self) -> np.ndarray:
        """Produce a clean binary wall mask using morphological segmentation."""
        if self.image is None:
            return np.zeros((self.height, self.width), dtype=np.uint8)
            
        # 1. Invert if light background
        if np.mean(self.image) > 127:
            img = 255 - self.image
        else:
            img = self.image.copy()
            
        # 2. Morphological close to fill gaps in walls
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        closed = cv2.morphologyEx(img, cv2.MORPH_CLOSE, kernel)
        
        # 3. Use distance transform to identify thick regions (walls)
        dist = cv2.distanceTransform(closed, cv2.DIST_L2, 5)
        _, wall_mask = cv2.threshold(dist, 2, 255, cv2.THRESH_BINARY)
        wall_mask = wall_mask.astype(np.uint8)
        
        # 4. Remove small noise
        wall_mask = cv2.medianBlur(wall_mask, 5)
        
        return wall_mask

    def detect_doors_windows(self) -> Tuple[List[Door], List[Window]]:
        """Detect openings with confidence-based filtering."""
        doors = []
        windows = []
        
        # Real implementation would use template matching or a small CNN
        # Heuristic-based fallback below:
        
        if self.image is None:
            return doors, windows
            
        # Detect candidates using contours
        inv = 255 - self.image if np.mean(self.image) > 127 else self.image
        contours, _ = cv2.findContours(inv, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            area = w * h
            
            # Door candidate
            if 600 < area < 12000:
                # Check for door-like aspect ratio
                ar = w / h
                if 0.5 < ar < 2.0:
                    conf = 0.7  # Higher for door-sized objects
                    doors.append(Door(
                        id=f"door_{uuid.uuid4().hex[:8]}",
                        bbox=[float(x), float(y), float(x + w), float(y + h)],
                        confidence=conf,
                        width=float(min(w, h))
                    ))
            
            # Window candidate
            elif 150 < area < 4000:
                ar = w / h
                if ar > 2.5 or ar < 0.4:
                    conf = 0.65
                    windows.append(Window(
                        id=f"window_{uuid.uuid4().hex[:8]}",
                        bbox=[float(x), float(y), float(x + w), float(y + h)],
                        confidence=conf,
                        width=float(min(w, h))
                    ))

        # Enforce Rule: If confidence < 0.6, DO NOT export as CAD entities.
        # Here we only add if conf >= 0.6
        doors = [d for d in doors if d.confidence >= 0.6]
        windows = [w for w in windows if w.confidence >= 0.6]
        
        return doors, windows

    def extract_dimensions_and_labels(self) -> Tuple[List[TextLabel], List[Dimension]]:
        """Extract room labels and parse dimensions with confidence scoring."""
        # This would interface with Tesseract/EasyOCR
        # For now return placeholder labels found in image
        labels = []
        dims = []
        
        # Example label extraction (heuristic)
        # texts = self.detect_text() ... etc
        
        return labels, dims
    
    def detect_walls(self) -> List[Wall]:
        """Detect wall segments using line detection."""
        walls = []
        
        if self.image is None:
            return walls
        
        # Invert image if needed (walls should be dark)
        if np.mean(self.image) > 127:
            img = 255 - self.image
        else:
            img = self.image.copy()
        
        # Edge detection
        edges = cv2.Canny(img, 50, 150, apertureSize=3)
        
        # Morphological operations to connect broken lines
        kernel = np.ones((3, 3), np.uint8)
        edges = cv2.dilate(edges, kernel, iterations=1)
        edges = cv2.erode(edges, kernel, iterations=1)
        
        # Probabilistic Hough Transform
        lines = cv2.HoughLinesP(
            edges,
            rho=1,
            theta=np.pi / 180,
            threshold=50,
            minLineLength=30,
            maxLineGap=10
        )
        
        if lines is None:
            return walls
        
        # Convert to wall segments
        for i, line in enumerate(lines):
            x1, y1, x2, y2 = line[0]
            
            # Calculate line length
            length = np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
            
            # Filter very short lines
            if length < 20:
                continue
            
            # Estimate confidence based on line length and straightness
            confidence = min(0.95, 0.5 + (length / 500))
            
            wall = Wall(
                id=f"wall_{uuid.uuid4().hex[:8]}",
                polyline=[[float(x1), float(y1)], [float(x2), float(y2)]],
                confidence=confidence,
            )
            walls.append(wall)
        
        # Merge collinear segments
        walls = self._merge_collinear_walls(walls)
        
        return walls
    
    def _merge_collinear_walls(
        self,
        walls: List[Wall],
        angle_threshold: float = 5.0,
        distance_threshold: float = 20.0
    ) -> List[Wall]:
        """Merge collinear wall segments."""
        if len(walls) < 2:
            return walls
        
        merged = []
        used = set()
        
        for i, wall1 in enumerate(walls):
            if i in used:
                continue
            
            pts1 = wall1.polyline
            angle1 = np.arctan2(
                pts1[1][1] - pts1[0][1],
                pts1[1][0] - pts1[0][0]
            ) * 180 / np.pi
            
            # Find walls to merge with
            to_merge = [wall1]
            
            for j, wall2 in enumerate(walls):
                if i == j or j in used:
                    continue
                
                pts2 = wall2.polyline
                angle2 = np.arctan2(
                    pts2[1][1] - pts2[0][1],
                    pts2[1][0] - pts2[0][0]
                ) * 180 / np.pi
                
                # Check if angles are similar
                angle_diff = abs(angle1 - angle2) % 180
                if angle_diff > angle_threshold and (180 - angle_diff) > angle_threshold:
                    continue
                
                # Check if endpoints are close
                min_dist = min(
                    self._point_distance(pts1[0], pts2[0]),
                    self._point_distance(pts1[0], pts2[1]),
                    self._point_distance(pts1[1], pts2[0]),
                    self._point_distance(pts1[1], pts2[1]),
                )
                
                if min_dist <= distance_threshold:
                    to_merge.append(wall2)
                    used.add(j)
            
            # Merge walls
            if len(to_merge) > 1:
                all_points = []
                for w in to_merge:
                    all_points.extend(w.polyline)
                
                # Find extremes
                all_points = np.array(all_points)
                
                # Use PCA to find main axis
                mean = np.mean(all_points, axis=0)
                centered = all_points - mean
                
                if len(centered) >= 2:
                    cov = np.cov(centered.T)
                    eigenvalues, eigenvectors = np.linalg.eig(cov)
                    main_axis = eigenvectors[:, np.argmax(eigenvalues)]
                    
                    # Project points onto main axis
                    projections = np.dot(centered, main_axis)
                    min_idx = np.argmin(projections)
                    max_idx = np.argmax(projections)
                    
                    merged_wall = Wall(
                        id=f"wall_{uuid.uuid4().hex[:8]}",
                        polyline=[
                            all_points[min_idx].tolist(),
                            all_points[max_idx].tolist()
                        ],
                        confidence=max(w.confidence for w in to_merge),
                    )
                    merged.append(merged_wall)
                else:
                    merged.append(wall1)
            else:
                merged.append(wall1)
            
            used.add(i)
        
        return merged
    
    def _point_distance(self, p1: list, p2: list) -> float:
        """Calculate distance between two points."""
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)
    
    def detect_doors(self) -> List[Door]:
        """Detect doors by looking for arc patterns or gaps in walls."""
        doors = []
        
        if self.image is None:
            return doors
        
        # Door detection using arc/circle detection
        # Doors typically show as quarter circles (swing arcs)
        
        img = self.image.copy()
        if np.mean(img) > 127:
            img = 255 - img
        
        # Apply blur to reduce noise
        blurred = cv2.GaussianBlur(img, (9, 9), 2)
        
        # Detect circles (door swings)
        circles = cv2.HoughCircles(
            blurred,
            cv2.HOUGH_GRADIENT,
            dp=1,
            minDist=50,
            param1=100,
            param2=30,
            minRadius=20,
            maxRadius=100
        )
        
        if circles is not None:
            circles = np.uint16(np.around(circles))
            for circle in circles[0, :]:
                cx, cy, r = circle
                
                # Create bounding box for door
                door = Door(
                    id=f"door_{uuid.uuid4().hex[:8]}",
                    bbox=[
                        float(cx - r),
                        float(cy - r),
                        float(cx + r),
                        float(cy + r)
                    ],
                    swing="unknown",
                    width=float(r * 2),
                    confidence=0.6,
                )
                doors.append(door)
        
        # Also detect rectangular door openings
        # (gaps in walls that look like doors)
        contours, _ = cv2.findContours(
            img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if 500 < area < 10000:  # Door-sized regions
                x, y, w, h = cv2.boundingRect(contour)
                aspect_ratio = w / h if h > 0 else 0
                
                # Doors typically have aspect ratio between 0.3 and 3
                if 0.3 < aspect_ratio < 3:
                    rect = cv2.minAreaRect(contour)
                    
                    door = Door(
                        id=f"door_{uuid.uuid4().hex[:8]}",
                        bbox=[float(x), float(y), float(x + w), float(y + h)],
                        swing="unknown",
                        width=float(min(w, h)),
                        confidence=0.5,
                    )
                    doors.append(door)
        
        # Remove duplicates based on overlap
        doors = self._remove_overlapping(doors)
        
        return doors[:20]  # Limit to reasonable number
    
    def detect_windows(self) -> List[Window]:
        """Detect windows by looking for parallel lines in walls."""
        windows = []
        
        if self.image is None:
            return windows
        
        img = self.image.copy()
        if np.mean(img) > 127:
            img = 255 - img
        
        # Windows appear as parallel lines or patterns in walls
        # Use morphological operations to detect them
        
        # Detect edges
        edges = cv2.Canny(img, 50, 150)
        
        # Use contours to find rectangular regions
        contours, _ = cv2.findContours(
            edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        
        for contour in contours:
            # Approximate contour
            epsilon = 0.02 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            
            # Windows often appear as rectangles
            if len(approx) >= 4:
                x, y, w, h = cv2.boundingRect(contour)
                area = w * h
                
                # Window-sized regions (smaller than doors, linear)
                if 200 < area < 5000:
                    aspect_ratio = w / h if h > 0 else 0
                    
                    # Windows are typically wide and thin OR thin and wide
                    if aspect_ratio > 2 or aspect_ratio < 0.5:
                        window = Window(
                            id=f"window_{uuid.uuid4().hex[:8]}",
                            bbox=[float(x), float(y), float(x + w), float(y + h)],
                            width=float(min(w, h)),
                            confidence=0.55,
                        )
                        windows.append(window)
        
        windows = self._remove_overlapping(windows)
        
        return windows[:30]  # Limit
    
    def detect_text(self) -> List[TextLabel]:
        """Detect text regions (not OCR, just detection)."""
        texts = []
        
        if self.image is None:
            return texts
        
        img = self.image.copy()
        
        # MSER (Maximally Stable Extremal Regions) for text detection
        mser = cv2.MSER_create()
        mser.setMinArea(50)
        mser.setMaxArea(5000)
        
        regions, _ = mser.detectRegions(img)
        
        # Group nearby regions into text blocks
        for region in regions:
            x, y, w, h = cv2.boundingRect(region)
            
            # Text-like regions
            if w > 10 and h > 5 and w < 500 and h < 100:
                text = TextLabel(
                    id=f"text_{uuid.uuid4().hex[:8]}",
                    text="[detected]",  # Placeholder, OCR would fill this
                    bbox=[float(x), float(y), float(x + w), float(y + h)],
                    confidence=0.4,
                )
                texts.append(text)
        
        # Merge overlapping text regions
        texts = self._merge_text_regions(texts)
        
        return texts[:50]
    
    def _merge_text_regions(self, texts: List[TextLabel]) -> List[TextLabel]:
        """Merge overlapping text regions."""
        if len(texts) < 2:
            return texts
        
        merged = []
        used = set()
        
        for i, text1 in enumerate(texts):
            if i in used:
                continue
            
            bbox1 = text1.bbox
            to_merge = [text1]
            
            for j, text2 in enumerate(texts):
                if i == j or j in used:
                    continue
                
                bbox2 = text2.bbox
                
                # Check horizontal proximity and vertical overlap
                h_gap = min(
                    abs(bbox1[2] - bbox2[0]),
                    abs(bbox2[2] - bbox1[0])
                )
                
                v_overlap = not (bbox1[3] < bbox2[1] or bbox2[3] < bbox1[1])
                
                if h_gap < 20 and v_overlap:
                    to_merge.append(text2)
                    used.add(j)
            
            # Create merged region
            if len(to_merge) > 1:
                all_bboxes = [t.bbox for t in to_merge]
                merged_bbox = [
                    min(b[0] for b in all_bboxes),
                    min(b[1] for b in all_bboxes),
                    max(b[2] for b in all_bboxes),
                    max(b[3] for b in all_bboxes),
                ]
                merged_text = TextLabel(
                    id=f"text_{uuid.uuid4().hex[:8]}",
                    text="[merged]",
                    bbox=merged_bbox,
                    confidence=max(t.confidence for t in to_merge),
                )
                merged.append(merged_text)
            else:
                merged.append(text1)
            
            used.add(i)
        
        return merged
    
    def detect_dimensions(self) -> List[Dimension]:
        """Detect dimension annotations."""
        dimensions = []
        
        # Dimensions typically consist of:
        # 1. A line with endpoints
        # 2. Text showing the measurement
        
        # For now, use text detection to find dimension-like patterns
        # Real implementation would use OCR to find measurements
        
        if self.image is None:
            return dimensions
        
        # Look for patterns that might be dimensions
        # (lines with text nearby)
        
        img = self.image.copy()
        if np.mean(img) > 127:
            img = 255 - img
        
        # Detect thin horizontal/vertical lines that might be dimension lines
        horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
        vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40))
        
        h_lines = cv2.morphologyEx(img, cv2.MORPH_OPEN, horizontal_kernel)
        v_lines = cv2.morphologyEx(img, cv2.MORPH_OPEN, vertical_kernel)
        
        combined = cv2.add(h_lines, v_lines)
        
        # Find contours of dimension lines
        contours, _ = cv2.findContours(
            combined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            
            # Dimension lines are typically thin
            if (w > 50 and h < 20) or (h > 50 and w < 20):
                dim = Dimension(
                    id=f"dim_{uuid.uuid4().hex[:8]}",
                    raw="[detected]",
                    bbox=[float(x), float(y), float(x + w), float(y + h)],
                    confidence=0.3,
                )
                dimensions.append(dim)
        
        return dimensions[:30]
    
    def detect_stairs(self) -> List[Stair]:
        """Detect staircases by looking for parallel lines."""
        stairs = []
        
        if self.image is None:
            return stairs
        
        # Stairs appear as sets of parallel lines
        img = self.image.copy()
        if np.mean(img) > 127:
            img = 255 - img
        
        # Use morphological operations to detect repeated patterns
        horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 2))
        detected = cv2.morphologyEx(img, cv2.MORPH_OPEN, horizontal_kernel)
        
        # Find regions with many parallel lines
        contours, _ = cv2.findContours(
            detected, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        
        # Group nearby contours
        if len(contours) < 3:
            return stairs
        
        bboxes = [cv2.boundingRect(c) for c in contours]
        
        # Look for vertically stacked parallel lines
        sorted_bboxes = sorted(bboxes, key=lambda b: b[1])
        
        groups = []
        current_group = [sorted_bboxes[0]]
        
        for i in range(1, len(sorted_bboxes)):
            prev = sorted_bboxes[i-1]
            curr = sorted_bboxes[i]
            
            # Check if vertically close and horizontally aligned
            v_gap = curr[1] - (prev[1] + prev[3])
            h_overlap = not (curr[0] > prev[0] + prev[2] or prev[0] > curr[0] + curr[2])
            
            if 0 < v_gap < 30 and h_overlap:
                current_group.append(curr)
            else:
                if len(current_group) >= 3:
                    groups.append(current_group)
                current_group = [curr]
        
        if len(current_group) >= 3:
            groups.append(current_group)
        
        # Create stair objects from groups
        for group in groups:
            x = min(b[0] for b in group)
            y = min(b[1] for b in group)
            x2 = max(b[0] + b[2] for b in group)
            y2 = max(b[1] + b[3] for b in group)
            
            stair = Stair(
                id=f"stair_{uuid.uuid4().hex[:8]}",
                bbox=[float(x), float(y), float(x2), float(y2)],
                step_count=len(group),
                confidence=0.5,
            )
            stairs.append(stair)
        
        return stairs[:5]
    
    def _remove_overlapping(self, elements: list) -> list:
        """Remove overlapping elements, keeping higher confidence ones."""
        if len(elements) < 2:
            return elements
        
        # Sort by confidence (descending)
        elements = sorted(elements, key=lambda e: e.confidence, reverse=True)
        
        kept = []
        for elem in elements:
            overlap = False
            for kept_elem in kept:
                if self._boxes_overlap(elem.bbox, kept_elem.bbox):
                    overlap = True
                    break
            
            if not overlap:
                kept.append(elem)
        
        return kept
    
    def _boxes_overlap(
        self,
        box1: list,
        box2: list,
        threshold: float = 0.3
    ) -> bool:
        """Check if two bounding boxes overlap significantly."""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])
        
        if x2 <= x1 or y2 <= y1:
            return False
        
        intersection = (x2 - x1) * (y2 - y1)
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        
        union = area1 + area2 - intersection
        iou = intersection / union if union > 0 else 0
        
        return iou > threshold


def extract_features(preprocessed_path: Path) -> dict:
    """Main extraction function."""
    extractor = FeatureExtractor()
    
    image = extractor.load_image(preprocessed_path)
    features = extractor.extract_all(image)
    
    return {
        "features": features.model_dump(),
        "counts": features.get_counts(),
        "overall_confidence": features.overall_confidence,
        "logs": extractor.logs,
    }
