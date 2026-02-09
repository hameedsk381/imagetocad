"""Geometry editing endpoints."""

from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...core.storage import JobStorage
from ...models.geometry import VectorizedGeometry, Wall, Door, Window

router = APIRouter(prefix="/edit", tags=["Edit"])


class DeleteElementRequest(BaseModel):
    """Request to delete an element."""
    job_id: str
    element_type: str  # wall, door, window
    element_id: str


class MergeWallsRequest(BaseModel):
    """Request to merge walls."""
    job_id: str
    wall_ids: List[str]


class SnapPointRequest(BaseModel):
    """Request to snap a point."""
    job_id: str
    wall_id: str
    point_index: int  # 0 or 1
    target_point: List[float]


class RedrawWallRequest(BaseModel):
    """Request to redraw a wall."""
    job_id: str
    wall_id: Optional[str] = None  # None for new wall
    points: List[List[float]]


class EditResponse(BaseModel):
    """Response for edit operations."""
    success: bool
    message: str


@router.post("/delete", response_model=EditResponse)
async def delete_element(request: DeleteElementRequest):
    """
    Delete a geometry element.
    """
    storage = JobStorage(request.job_id)
    
    # Load geometry
    geometry_dict = await storage.load_json(storage.vectorized_json_path)
    if not geometry_dict:
        raise HTTPException(status_code=404, detail="Geometry not found")
    
    geometry = VectorizedGeometry(**geometry_dict)
    
    # Find and delete element
    deleted = False
    
    if request.element_type == "wall":
        for i, wall in enumerate(geometry.walls):
            if wall.id == request.element_id:
                geometry.walls.pop(i)
                deleted = True
                break
    
    elif request.element_type == "door":
        for i, door in enumerate(geometry.doors):
            if door.id == request.element_id:
                geometry.doors.pop(i)
                deleted = True
                break
    
    elif request.element_type == "window":
        for i, window in enumerate(geometry.windows):
            if window.id == request.element_id:
                geometry.windows.pop(i)
                deleted = True
                break
    
    else:
        raise HTTPException(status_code=400, detail=f"Unknown element type: {request.element_type}")
    
    if not deleted:
        raise HTTPException(status_code=404, detail="Element not found")
    
    # Save updated geometry
    await storage.save_json(storage.vectorized_json_path, geometry.model_dump())
    
    return EditResponse(success=True, message=f"Deleted {request.element_type} {request.element_id}")


@router.post("/merge-walls", response_model=EditResponse)
async def merge_walls(request: MergeWallsRequest):
    """
    Merge multiple wall segments into one.
    """
    storage = JobStorage(request.job_id)
    
    geometry_dict = await storage.load_json(storage.vectorized_json_path)
    if not geometry_dict:
        raise HTTPException(status_code=404, detail="Geometry not found")
    
    geometry = VectorizedGeometry(**geometry_dict)
    
    # Find walls to merge
    walls_to_merge = []
    remaining_walls = []
    
    for wall in geometry.walls:
        if wall.id in request.wall_ids:
            walls_to_merge.append(wall)
        else:
            remaining_walls.append(wall)
    
    if len(walls_to_merge) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 walls to merge")
    
    # Collect all points
    import numpy as np
    import uuid
    
    all_points = []
    for wall in walls_to_merge:
        all_points.extend(wall.polyline)
    
    all_points = np.array(all_points)
    
    # Find extremes (simplified merge - uses first and last points along main axis)
    if len(all_points) >= 2:
        mean = np.mean(all_points, axis=0)
        centered = all_points - mean
        
        cov = np.cov(centered.T)
        if cov.ndim == 2:
            eigenvalues, eigenvectors = np.linalg.eig(cov)
            main_axis = eigenvectors[:, np.argmax(eigenvalues)]
        else:
            main_axis = np.array([1, 0])
        
        projections = np.dot(centered, main_axis)
        min_idx = np.argmin(projections)
        max_idx = np.argmax(projections)
        
        merged_wall = Wall(
            id=f"wall_{uuid.uuid4().hex[:8]}",
            polyline=[
                all_points[min_idx].tolist(),
                all_points[max_idx].tolist()
            ],
            confidence=max(w.confidence for w in walls_to_merge),
        )
        
        remaining_walls.append(merged_wall)
    
    geometry.walls = remaining_walls
    
    await storage.save_json(storage.vectorized_json_path, geometry.model_dump())
    
    return EditResponse(success=True, message=f"Merged {len(walls_to_merge)} walls")


@router.post("/snap-point", response_model=EditResponse)
async def snap_point(request: SnapPointRequest):
    """
    Snap a wall endpoint to a target position.
    """
    storage = JobStorage(request.job_id)
    
    geometry_dict = await storage.load_json(storage.vectorized_json_path)
    if not geometry_dict:
        raise HTTPException(status_code=404, detail="Geometry not found")
    
    geometry = VectorizedGeometry(**geometry_dict)
    
    # Find wall
    found = False
    for wall in geometry.walls:
        if wall.id == request.wall_id:
            if request.point_index in [0, 1] and request.point_index < len(wall.polyline):
                wall.polyline[request.point_index] = request.target_point
                found = True
                break
    
    if not found:
        raise HTTPException(status_code=404, detail="Wall not found")
    
    await storage.save_json(storage.vectorized_json_path, geometry.model_dump())
    
    return EditResponse(success=True, message="Point snapped")


@router.post("/redraw-wall", response_model=EditResponse)
async def redraw_wall(request: RedrawWallRequest):
    """
    Redraw a wall segment or create a new one.
    """
    import uuid
    
    storage = JobStorage(request.job_id)
    
    geometry_dict = await storage.load_json(storage.vectorized_json_path)
    if not geometry_dict:
        raise HTTPException(status_code=404, detail="Geometry not found")
    
    geometry = VectorizedGeometry(**geometry_dict)
    
    if request.wall_id:
        # Update existing wall
        found = False
        for wall in geometry.walls:
            if wall.id == request.wall_id:
                wall.polyline = request.points
                found = True
                break
        
        if not found:
            raise HTTPException(status_code=404, detail="Wall not found")
        
        message = f"Updated wall {request.wall_id}"
    else:
        # Create new wall
        new_wall = Wall(
            id=f"wall_{uuid.uuid4().hex[:8]}",
            polyline=request.points,
            confidence=1.0,  # User-drawn
        )
        geometry.walls.append(new_wall)
        message = f"Created new wall {new_wall.id}"
    
    await storage.save_json(storage.vectorized_json_path, geometry.model_dump())
    
    return EditResponse(success=True, message=message)


@router.post("/regenerate-cad/{job_id}", response_model=EditResponse)
async def regenerate_cad(job_id: str):
    """
    Regenerate the CAD file after manual edits.
    """
    storage = JobStorage(job_id)
    
    # Load geometry and scale info
    geometry = await storage.load_json(storage.vectorized_json_path)
    if not geometry:
        raise HTTPException(status_code=404, detail="Geometry not found")
    
    metadata_dict = await storage.load_metadata()
    if not metadata_dict:
        raise HTTPException(status_code=404, detail="Job not found")
    
    scale_info = metadata_dict.get("scale_info", {})
    
    # Rebuild CAD
    from ...services.cad_builder import build_cad
    
    result = build_cad(geometry, scale_info, storage.dxf_path)
    
    return EditResponse(
        success=True,
        message=f"CAD regenerated with {sum(result['entity_counts'].values())} entities"
    )
