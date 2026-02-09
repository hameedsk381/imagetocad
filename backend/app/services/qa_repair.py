"""QA and Repair service.

Validates CAD geometry and automatically repairs common issues.
"""

from typing import List, Tuple, Set
import numpy as np

from ..models.geometry import (
    Wall, Door, Window, VectorizedGeometry
)
from ..models.job import QAResult
from ..core.config import settings


class QAChecker:
    """Quality assurance checks for CAD geometry."""
    
    def __init__(self):
        self.logs: list[str] = []
        self.issues: list[str] = []
    
    def log(self, message: str) -> None:
        """Add a log message."""
        self.logs.append(message)
    
    def add_issue(self, issue: str) -> None:
        """Record an issue found."""
        self.issues.append(issue)
        self.log(f"Issue: {issue}")
    
    def check_all(self, geometry: VectorizedGeometry) -> QAResult:
        """Run all QA checks."""
        self.issues.clear()
        self.log("Starting QA checks...")
        
        # Check 1: Duplicate lines
        dup_count = self.check_duplicate_lines(geometry.walls)
        if dup_count > 0:
            self.add_issue(f"Found {dup_count} duplicate wall segments")
        
        # Check 2: Tiny segments
        tiny_count = self.check_tiny_segments(geometry.walls)
        if tiny_count > 0:
            self.add_issue(f"Found {tiny_count} tiny wall segments (< {settings.min_segment_length_px}px)")
        
        # Check 3: Doors touch walls
        orphan_doors = self.check_doors_touch_walls(geometry.doors, geometry.walls)
        if orphan_doors:
            self.add_issue(f"Found {len(orphan_doors)} doors not touching walls")
        
        # Check 4: Windows touch walls
        orphan_windows = self.check_windows_touch_walls(geometry.windows, geometry.walls)
        if orphan_windows:
            self.add_issue(f"Found {len(orphan_windows)} windows not touching walls")
        
        # Check 5: Wall closure (optional check)
        unclosed = self.check_wall_closure(geometry.walls)
        if unclosed:
            self.add_issue(f"Found {len(unclosed)} potentially unclosed wall chains")
        
        metrics = {
            "open_endpoints": len(unclosed),
            "avg_segment_length": np.mean([self._point_distance(w.polyline[0], w.polyline[1]) for w in geometry.walls]) if geometry.walls else 0,
            "orthogonal_ratio": self._calculate_orthogonal_ratio(geometry.walls)
        }
        
        passed = len(self.issues) == 0
        
        self.log(f"QA {'PASSED' if passed else 'FAILED'} with {len(self.issues)} issues")
        
        return {
            "ok": passed,
            "issues": [{"type": "QA_WARNING", "message": issue} for issue in self.issues],
            "metrics": metrics
        }
    
    def _calculate_orthogonal_ratio(self, walls: List[Wall]) -> float:
        """Calculate the ratio of strictly orthogonal segments."""
        if not walls: return 1.0
        ortho_count = 0
        for wall in walls:
            pts = wall.polyline
            delta = np.array(pts[1]) - np.array(pts[0])
            angle = abs(np.arctan2(delta[1], delta[0]) * 180 / np.pi) % 90
            if angle < 1.0 or angle > 89.0:
                ortho_count += 1
        return ortho_count / len(walls)
    
    def check_duplicate_lines(self, walls: List[Wall], threshold: float = 3.0) -> int:
        """Check for duplicate wall segments."""
        count = 0
        
        for i, wall1 in enumerate(walls):
            for j, wall2 in enumerate(walls):
                if i >= j:
                    continue
                
                if self._are_segments_duplicate(
                    wall1.polyline, wall2.polyline, threshold
                ):
                    count += 1
        
        return count
    
    def _are_segments_duplicate(
        self,
        seg1: List[List[float]],
        seg2: List[List[float]],
        threshold: float
    ) -> bool:
        """Check if two segments are duplicates."""
        if len(seg1) < 2 or len(seg2) < 2:
            return False
        
        dist1 = (
            self._point_distance(seg1[0], seg2[0]) +
            self._point_distance(seg1[1], seg2[1])
        )
        dist2 = (
            self._point_distance(seg1[0], seg2[1]) +
            self._point_distance(seg1[1], seg2[0])
        )
        
        return min(dist1, dist2) < threshold * 2
    
    def check_tiny_segments(self, walls: List[Wall]) -> int:
        """Check for segments below minimum length."""
        count = 0
        min_len = settings.min_segment_length_px
        
        for wall in walls:
            pts = wall.polyline
            if len(pts) >= 2:
                length = self._point_distance(pts[0], pts[1])
                if length < min_len:
                    count += 1
        
        return count
    
    def check_doors_touch_walls(
        self,
        doors: List[Door],
        walls: List[Wall],
        threshold: float = 10.0
    ) -> List[str]:
        """Check that doors are positioned on walls."""
        orphans = []
        
        for door in doors:
            touches = False
            door_center = [
                (door.bbox[0] + door.bbox[2]) / 2,
                (door.bbox[1] + door.bbox[3]) / 2,
            ]
            
            for wall in walls:
                dist = self._point_to_segment_distance(
                    door_center, wall.polyline
                )
                if dist < threshold:
                    touches = True
                    break
            
            if not touches:
                orphans.append(door.id)
        
        return orphans
    
    def check_windows_touch_walls(
        self,
        windows: List[Window],
        walls: List[Wall],
        threshold: float = 10.0
    ) -> List[str]:
        """Check that windows are positioned on walls."""
        orphans = []
        
        for window in windows:
            touches = False
            window_center = [
                (window.bbox[0] + window.bbox[2]) / 2,
                (window.bbox[1] + window.bbox[3]) / 2,
            ]
            
            for wall in walls:
                dist = self._point_to_segment_distance(
                    window_center, wall.polyline
                )
                if dist < threshold:
                    touches = True
                    break
            
            if not touches:
                orphans.append(window.id)
        
        return orphans
    
    def check_wall_closure(
        self,
        walls: List[Wall],
        threshold: float = 5.0
    ) -> List[List[str]]:
        """Check for unclosed wall chains that should be closed."""
        # Build endpoint graph
        endpoints = []
        for wall in walls:
            pts = wall.polyline
            if len(pts) >= 2:
                endpoints.append({
                    "wall_id": wall.id,
                    "point_idx": 0,
                    "point": pts[0],
                })
                endpoints.append({
                    "wall_id": wall.id,
                    "point_idx": 1,
                    "point": pts[1],
                })
        
        # Find endpoints that don't connect to anything
        orphan_endpoints = []
        
        for ep in endpoints:
            connected = False
            for other in endpoints:
                if ep["wall_id"] == other["wall_id"]:
                    continue
                
                if self._point_distance(ep["point"], other["point"]) < threshold:
                    connected = True
                    break
            
            if not connected:
                orphan_endpoints.append(ep)
        
        # Group nearby orphan endpoints (potential closure points)
        unclosed = []
        used = set()
        
        for i, ep1 in enumerate(orphan_endpoints):
            if i in used:
                continue
            
            group = [ep1["wall_id"]]
            
            for j, ep2 in enumerate(orphan_endpoints):
                if i == j or j in used:
                    continue
                
                dist = self._point_distance(ep1["point"], ep2["point"])
                if threshold < dist < threshold * 5:  # Close but not connected
                    group.append(ep2["wall_id"])
                    used.add(j)
            
            if len(group) > 1:
                unclosed.append(group)
            
            used.add(i)
        
        return unclosed
    
    def _point_distance(self, p1: list, p2: list) -> float:
        """Calculate distance between two points."""
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)
    
    def _point_to_segment_distance(
        self,
        point: list,
        segment: List[List[float]]
    ) -> float:
        """Calculate distance from point to line segment."""
        if len(segment) < 2:
            return float('inf')
        
        p = np.array(point)
        a = np.array(segment[0])
        b = np.array(segment[1])
        
        ab = b - a
        ap = p - a
        
        ab_len_sq = np.dot(ab, ab)
        if ab_len_sq == 0:
            return np.linalg.norm(ap)
        
        t = np.clip(np.dot(ap, ab) / ab_len_sq, 0, 1)
        projection = a + t * ab
        
        return np.linalg.norm(p - projection)


class AutoRepairer:
    """Automatic repair of common CAD geometry issues."""
    
    def __init__(self):
        self.logs: list[str] = []
        self.fixes: list[str] = []
    
    def log(self, message: str) -> None:
        """Add a log message."""
        self.logs.append(message)
    
    def add_fix(self, fix: str) -> None:
        """Record a fix applied."""
        self.fixes.append(fix)
        self.log(f"Fixed: {fix}")
    
    def repair_all(self, geometry: VectorizedGeometry) -> VectorizedGeometry:
        """Apply all automatic repairs."""
        self.fixes.clear()
        self.log("Starting auto-repair...")
        
        # Repair 1: Remove duplicates
        orig_count = len(geometry.walls)
        geometry.walls = self.remove_duplicate_walls(geometry.walls)
        removed = orig_count - len(geometry.walls)
        if removed > 0:
            self.add_fix(f"Removed {removed} duplicate wall segments")
        
        # Repair 2: Remove tiny segments
        orig_count = len(geometry.walls)
        geometry.walls = self.remove_tiny_segments(geometry.walls)
        removed = orig_count - len(geometry.walls)
        if removed > 0:
            self.add_fix(f"Removed {removed} tiny wall segments")
        
        # Repair 3: Snap orphan doors to nearest wall
        snapped = self.snap_doors_to_walls(geometry.doors, geometry.walls)
        if snapped > 0:
            self.add_fix(f"Snapped {snapped} doors to nearest walls")
        
        # Repair 4: Snap orphan windows to nearest wall
        snapped = self.snap_windows_to_walls(geometry.windows, geometry.walls)
        if snapped > 0:
            self.add_fix(f"Snapped {snapped} windows to nearest walls")
        
        # Repair 5: Close small gaps
        closed = self.close_wall_gaps(geometry.walls)
        if closed > 0:
            self.add_fix(f"Closed {closed} wall gaps")
        
        self.log(f"Auto-repair completed with {len(self.fixes)} fixes")
        
        return geometry
    
    def remove_duplicate_walls(
        self,
        walls: List[Wall],
        threshold: float = 3.0
    ) -> List[Wall]:
        """Remove duplicate wall segments."""
        keep = []
        
        for wall in walls:
            is_dup = False
            for existing in keep:
                if self._are_segments_duplicate(
                    wall.polyline, existing.polyline, threshold
                ):
                    is_dup = True
                    break
            
            if not is_dup:
                keep.append(wall)
        
        return keep
    
    def _are_segments_duplicate(
        self,
        seg1: List[List[float]],
        seg2: List[List[float]],
        threshold: float
    ) -> bool:
        """Check if two segments are duplicates."""
        if len(seg1) < 2 or len(seg2) < 2:
            return False
        
        dist1 = (
            self._point_distance(seg1[0], seg2[0]) +
            self._point_distance(seg1[1], seg2[1])
        )
        dist2 = (
            self._point_distance(seg1[0], seg2[1]) +
            self._point_distance(seg1[1], seg2[0])
        )
        
        return min(dist1, dist2) < threshold * 2
    
    def remove_tiny_segments(self, walls: List[Wall]) -> List[Wall]:
        """Remove segments below minimum length."""
        min_len = settings.min_segment_length_px
        keep = []
        
        for wall in walls:
            pts = wall.polyline
            if len(pts) >= 2:
                length = self._point_distance(pts[0], pts[1])
                if length >= min_len:
                    keep.append(wall)
        
        return keep
    
    def snap_doors_to_walls(
        self,
        doors: List[Door],
        walls: List[Wall],
        threshold: float = 20.0
    ) -> int:
        """Snap doors to nearest wall if close enough."""
        snapped = 0
        
        for door in doors:
            door_center = [
                (door.bbox[0] + door.bbox[2]) / 2,
                (door.bbox[1] + door.bbox[3]) / 2,
            ]
            
            min_dist = float('inf')
            nearest_wall = None
            
            for wall in walls:
                dist = self._point_to_segment_distance(
                    door_center, wall.polyline
                )
                if dist < min_dist:
                    min_dist = dist
                    nearest_wall = wall
            
            if nearest_wall and min_dist < threshold:
                door.connected_wall_id = nearest_wall.id
                snapped += 1
        
        return snapped
    
    def snap_windows_to_walls(
        self,
        windows: List[Window],
        walls: List[Wall],
        threshold: float = 20.0
    ) -> int:
        """Snap windows to nearest wall if close enough."""
        snapped = 0
        
        for window in windows:
            window_center = [
                (window.bbox[0] + window.bbox[2]) / 2,
                (window.bbox[1] + window.bbox[3]) / 2,
            ]
            
            min_dist = float('inf')
            nearest_wall = None
            
            for wall in walls:
                dist = self._point_to_segment_distance(
                    window_center, wall.polyline
                )
                if dist < min_dist:
                    min_dist = dist
                    nearest_wall = wall
            
            if nearest_wall and min_dist < threshold:
                window.connected_wall_id = nearest_wall.id
                snapped += 1
        
        return snapped
    
    def close_wall_gaps(self, walls: List[Wall]) -> int:
        """Close small gaps between wall endpoints."""
        closed = 0
        threshold = settings.gap_tolerance_px
        
        # Build endpoint map
        endpoints = {}
        for i, wall in enumerate(walls):
            pts = wall.polyline
            if len(pts) >= 2:
                endpoints[(i, 0)] = pts[0]
                endpoints[(i, 1)] = pts[1]
        
        # Find and merge nearby endpoints
        merged = {}
        
        for key1, pt1 in endpoints.items():
            if key1 in merged:
                continue
            
            for key2, pt2 in endpoints.items():
                if key1[0] == key2[0]:  # Same wall
                    continue
                if key2 in merged:
                    continue
                
                dist = self._point_distance(pt1, pt2)
                if 0 < dist < threshold:
                    # Merge to midpoint
                    midpoint = [
                        (pt1[0] + pt2[0]) / 2,
                        (pt1[1] + pt2[1]) / 2,
                    ]
                    merged[key1] = midpoint
                    merged[key2] = midpoint
                    closed += 1
        
        # Apply merges
        for (wall_idx, point_idx), new_point in merged.items():
            walls[wall_idx].polyline[point_idx] = new_point
        
        return closed
    
    def _point_distance(self, p1: list, p2: list) -> float:
        """Calculate distance between two points."""
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)
    
    def _point_to_segment_distance(
        self,
        point: list,
        segment: List[List[float]]
    ) -> float:
        """Calculate distance from point to line segment."""
        if len(segment) < 2:
            return float('inf')
        
        p = np.array(point)
        a = np.array(segment[0])
        b = np.array(segment[1])
        
        ab = b - a
        ap = p - a
        
        ab_len_sq = np.dot(ab, ab)
        if ab_len_sq == 0:
            return np.linalg.norm(ap)
        
        t = np.clip(np.dot(ap, ab) / ab_len_sq, 0, 1)
        projection = a + t * ab
        
        return np.linalg.norm(p - projection)


def run_qa_loop(geometry_dict: dict, max_iterations: int = 3) -> dict:
    """Run QA check and repair loop."""
    geometry = VectorizedGeometry(**geometry_dict)
    
    results = []
    
    for iteration in range(max_iterations):
        # Check
        checker = QAChecker()
        qa_result = checker.check_all(geometry)
        qa_result.iteration = iteration + 1
        
        if qa_result.passed:
            results.append(qa_result.model_dump())
            break
        
        # Repair
        repairer = AutoRepairer()
        geometry = repairer.repair_all(geometry)
        
        qa_result.issues_fixed = repairer.fixes
        results.append(qa_result.model_dump())
        
        # Check if repair helped
        if len(repairer.fixes) == 0:
            # No more fixes possible
            break
    
    # Final check
    final_checker = QAChecker()
    final_result = final_checker.check_all(geometry)
    
    return {
        "geometry": geometry.model_dump(),
        "qa_results": results,
        "passed": final_result.passed,
        "remaining_warnings": final_result.issues_found,
        "iterations": len(results),
    }
