"""
TrafficVision AI — Triple Riding Detector
=========================================
Uses YOLOv8x to detect motorcycles and persons, and applies filtering
to associate riders with bikes and identify triple riding violations.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from ultralytics import YOLO

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tunables
# ---------------------------------------------------------------------------
PERSON_CONF_MIN   = 0.35   # Slightly higher confidence
PERSON_AREA_MIN   = 2000   # Increased minimum area to filter small background people
OVERLAP_THRESHOLD = 0.35   # Stricter overlap threshold for rider-bike matching
BIKE_EXPAND_RATIO = 0.1   
MAX_RIDERS        = 3      # Realistically a two-wheeler can carry at most 3 people
PERSON_IOU_NMS    = 0.50   # IoU threshold for NMS deduplication of person detections

# Use YOLOv8x (Extra Large) for highest detection accuracy
_MODEL_PATH: Path = Path(__file__).resolve().parent.parent / "models" / "yolov8x.pt"
_model: YOLO | None = None

def _get_model() -> YOLO:
    global _model
    if _model is None:
        try:
            if not _MODEL_PATH.exists():
                logger.info("YOLOv8x model not found at %s. Ultralytics will download it.", _MODEL_PATH)
            
            # YOLO will automatically download if given just the filename
            _model = YOLO(str(_MODEL_PATH) if _MODEL_PATH.exists() else "yolov8x.pt")
            logger.info("YOLOv8x loaded for Triple Riding Detection")
        except Exception:
            logger.exception("Failed to initialize YOLOv8x for Triple Riding.")
            raise
    return _model

# ---------------------------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------------------------

def _overlap_ratio(person_box: list[int], bike_box: list[int]) -> float:
    px1, py1, px2, py2 = person_box
    bx1, by1, bx2, by2 = bike_box

    ix1 = max(px1, bx1)
    iy1 = max(py1, by1)
    ix2 = min(px2, bx2)
    iy2 = min(py2, by2)

    if ix1 >= ix2 or iy1 >= iy2:
        return 0.0

    intersection = (ix2 - ix1) * (iy2 - iy1)
    person_area  = (px2 - px1) * (py2 - py1)
    return intersection / person_area if person_area > 0 else 0.0

def _iou(box_a: list[int], box_b: list[int]) -> float:
    """Compute Intersection over Union between two boxes."""
    ax1, ay1, ax2, ay2 = box_a[:4]
    bx1, by1, bx2, by2 = box_b[:4]

    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)

    if ix1 >= ix2 or iy1 >= iy2:
        return 0.0

    intersection = (ix2 - ix1) * (iy2 - iy1)
    area_a = (ax2 - ax1) * (ay2 - ay1)
    area_b = (bx2 - bx1) * (by2 - by1)
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0

def _nms_persons(persons: list[list], iou_threshold: float = PERSON_IOU_NMS) -> list[list]:
    """Apply non-max suppression to deduplicate overlapping person detections.
    
    Each person entry is [x1, y1, x2, y2, conf].
    """
    if not persons:
        return []
    
    # Sort by confidence descending
    sorted_persons = sorted(persons, key=lambda p: p[4], reverse=True)
    keep = []
    
    while sorted_persons:
        best = sorted_persons.pop(0)
        keep.append(best)
        
        remaining = []
        for p in sorted_persons:
            if _iou(best[:4], p[:4]) < iou_threshold:
                remaining.append(p)
        sorted_persons = remaining
    
    return keep

def _expand_bike_box_downward(bike_box: list[int], ratio: float = BIKE_EXPAND_RATIO) -> list[int]:
    """Expand only the bottom edge — catches rear passenger sitting behind the bike."""
    bx1, by1, bx2, by2 = bike_box
    height = by2 - by1
    return [bx1, by1, bx2, int(by2 + height * ratio)]

def _is_valid_person(box: list[int], conf: float) -> bool:
    """All three person filters in one place."""
    px1, py1, px2, py2 = box
    w = px2 - px1
    h = py2 - py1
    area = w * h

    if conf < PERSON_CONF_MIN:   
        return False
    if area < PERSON_AREA_MIN:   
        return False
    if w > h:                    
        return False
    return True

def _is_vertically_aligned_rider(person_box: list[int], bike_box: list[int]) -> bool:
    """Check if a person is vertically positioned as a rider (sitting on the bike).
    
    A valid rider's feet (bottom of bbox) should be near or above the bike's bottom edge.
    If the person's bottom extends significantly below the bike, they are likely
    standing beside the bike (a pedestrian).
    """
    _, _, _, py2 = person_box
    _, _, _, by2 = bike_box
    bx1, by1, bx2, _ = bike_box
    bike_height = by2 - by1
    
    # Allow person's feet to extend at most 30% below the bike bottom
    # (accounts for dangling legs etc.)
    max_allowed_foot_y = by2 + int(bike_height * 0.30)
    
    if py2 > max_allowed_foot_y:
        return False
    
    return True

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def detect_triple_riding(image_input: str | Path | np.ndarray, seatbelt_details: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Detect triple riding violations on an image.

    Returns:
        dict containing:
            - is_violation: bool
            - max_rider_count: int
            - details: list of bikes and their associated rider count/boxes
            - car_bboxes: list of detected car/bus/truck bounding boxes
    """
    if isinstance(image_input, (str, Path)):
        image_path = Path(image_input)
        if not image_path.exists():
            raise FileNotFoundError(f"Input image not found: {image_path}")
        results = _get_model().predict(source=str(image_path), verbose=False)[0]
    else:
        results = _get_model().predict(source=image_input, verbose=False)[0]

    motorcycles = []
    persons = []
    car_bboxes = []

    if seatbelt_details:
        for car in seatbelt_details:
            car_bboxes.append(car["vehicle_bbox"])

    if results.boxes is not None:
        # First pass: collect all car/bus/truck bounding boxes
        for box in results.boxes:
            if box.cls is None or box.xyxy is None:
                continue
            cls = int(box.cls[0].item())
            if cls in (2, 5, 7):  # Car, Bus, Truck
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                car_bboxes.append([x1, y1, x2, y2])

        # Second pass: collect motorcycles and persons, filtering out those inside cars
        for box in results.boxes:
            if box.cls is None or box.conf is None or box.xyxy is None:
                continue
                
            cls  = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())

            if cls == 3:  # COCO class 3 is motorcycle
                mx = (x1 + x2) / 2.0
                my = (y1 + y2) / 2.0
                is_in_car = False
                for cx1, cy1, cx2, cy2 in car_bboxes:
                    if cx1 <= mx <= cx2 and cy1 <= my <= cy2:
                        is_in_car = True
                        break
                if not is_in_car:
                    motorcycles.append([x1, y1, x2, y2])
            elif cls == 0:  # COCO class 0 is person
                px = (x1 + x2) / 2.0
                py = (y1 + y2) / 2.0
                is_in_car = False
                for cx1, cy1, cx2, cy2 in car_bboxes:
                    if cx1 <= px <= cx2 and cy1 <= py <= cy2:
                        is_in_car = True
                        break
                if not is_in_car:
                    if _is_valid_person([x1, y1, x2, y2], conf):
                        persons.append([x1, y1, x2, y2, conf])

    # Apply NMS to deduplicate overlapping person detections
    persons = _nms_persons(persons)
    
    logger.info("Valid persons after filtering + NMS: %d", len(persons))

    bike_details = []
    max_rider_count = 0
    is_violation = False

    for bike_id, bike in enumerate(motorcycles):
        bx1, by1, bx2, by2 = bike
        expanded_bike = _expand_bike_box_downward(bike)

        candidate_riders = []
        associated_rider_boxes = []

        for person in persons:
            px1, py1, px2, py2, conf = person
            
            # Filter 1: Person must be proportionally large compared to the bike
            person_height = py2 - py1
            bike_height = by2 - by1
            if person_height < 0.35 * bike_height:
                continue
            
            # Filter 2: Vertical alignment — person must be sitting on bike, not standing beside it
            if not _is_vertically_aligned_rider([px1, py1, px2, py2], bike):
                continue
                
            ratio = _overlap_ratio([px1, py1, px2, py2], expanded_bike)  

            if ratio > OVERLAP_THRESHOLD:
                area = (px2 - px1) * (py2 - py1)
                score = conf * ratio * area
                candidate_riders.append(score)
                associated_rider_boxes.append([px1, py1, px2, py2])

        candidate_riders.sort(reverse=True)
        rider_count = len(candidate_riders)
        rider_count = min(rider_count, MAX_RIDERS)

        if rider_count > max_rider_count:
            max_rider_count = rider_count

        if rider_count >= 3:
            is_violation = True

        bike_details.append({
            "bike_id": bike_id,
            "bbox": bike,
            "rider_count": rider_count,
            "rider_boxes": associated_rider_boxes[:rider_count]  # Only keep up to MAX_RIDERS boxes
        })

    logger.info("Triple riding check: violation=%s, max_riders=%d", is_violation, max_rider_count)
    
    return {
        "is_violation": is_violation,
        "max_rider_count": max_rider_count,
        "details": bike_details,
        "car_bboxes": car_bboxes,
    }
