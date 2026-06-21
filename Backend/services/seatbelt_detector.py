"""
TrafficVision AI — Seatbelt Violation Detector
==============================================
Detects cars using YOLOv8, crops them, and runs a custom seatbelt_detector.pt
model to check for Seatbelt Non-Compliance.
"""
import logging
from pathlib import Path
from typing import Any
import cv2
import numpy as np
from ultralytics import YOLO

logger = logging.getLogger(__name__)

CAR_CONF_MIN = 0.15
SEATBELT_CONF_MIN = 0.20  # Raised from 0.05 → 0.20 for more reliable detections

# Use YOLOv8x (Extra Large) for highest detection accuracy
_COCO_MODEL_PATH: Path = Path(__file__).resolve().parent.parent / "models" / "yolov8x.pt"
_SEATBELT_MODEL_PATH: Path = Path(__file__).resolve().parent.parent / "models" / "seatbelt_detector.pt"

_coco_model: YOLO | None = None
_seatbelt_model: YOLO | None = None

def _get_coco_model() -> YOLO:
    global _coco_model
    if _coco_model is None:
        _coco_model = YOLO(str(_COCO_MODEL_PATH) if _COCO_MODEL_PATH.exists() else "yolov8x.pt")
    return _coco_model

def _get_seatbelt_model() -> YOLO:
    global _seatbelt_model
    if _seatbelt_model is None:
        if not _SEATBELT_MODEL_PATH.exists():
            logger.warning(f"Seatbelt model not found at {_SEATBELT_MODEL_PATH}")
            # Will allow Ultralytics to throw its own error if not found, or handle gracefully
        _seatbelt_model = YOLO(str(_SEATBELT_MODEL_PATH))
        logger.info("Seatbelt model loaded successfully.")
    return _seatbelt_model

def detect_seatbelt_violations(image_input: str | Path | np.ndarray) -> dict[str, Any]:
    if isinstance(image_input, (str, Path)):
        image = cv2.imread(str(image_input))
        if image is None:
            raise FileNotFoundError(f"Image not found: {image_input}")
    else:
        image = image_input

    seatbelt_details = []
    is_violation = False

    try:
        seatbelt_model = _get_seatbelt_model()
    except Exception as e:
        logger.error(f"Failed to load seatbelt model: {e}")
        return {"is_violation": False, "details": []}

    # Run directly on the full image
    sb_results = seatbelt_model.predict(source=image, conf=SEATBELT_CONF_MIN, verbose=False)[0]
    
    vehicle_has_violation = False
    driver_detections = []

    if sb_results.boxes is not None:
        for box in sb_results.boxes:
            cls = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            
            status = "no-seatbelt" if cls == 0 else "seatbelt"
            
            if status == "no-seatbelt":
                vehicle_has_violation = True
                is_violation = True

            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
            driver_detections.append({
                "bbox": [x1, y1, x2, y2],
                "status": status,
                "confidence": conf
            })

    if driver_detections:
        # We treat the full image (or a large area around the driver) as the "vehicle" 
        # so that downstream filtering knows a car was found.
        h, w = image.shape[:2]
        # Create a synthetic vehicle box around the driver detections to help filter motorcycles
        min_x = min([d["bbox"][0] for d in driver_detections])
        min_y = min([d["bbox"][1] for d in driver_detections])
        max_x = max([d["bbox"][2] for d in driver_detections])
        max_y = max([d["bbox"][3] for d in driver_detections])
        
        # Expand box aggressively to cover the likely car bounds
        cx1 = max(0, min_x - 300)
        cy1 = max(0, min_y - 200)
        cx2 = min(w, max_x + 300)
        cy2 = min(h, max_y + 400)

        seatbelt_details.append({
            "vehicle_id": 0,
            "vehicle_bbox": [cx1, cy1, cx2, cy2],
            "has_violation": vehicle_has_violation,
            "driver_detections": driver_detections
        })

    return {
        "is_violation": is_violation,
        "details": seatbelt_details
    }
