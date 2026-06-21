"""
TrafficVision AI — Signal & Stop Line Detection
================================================
Detects traffic light state (RED/YELLOW/GREEN/NONE), stop line position,
and evaluates whether vehicles have crossed the stop line during a non-green signal.

Uses:
  - traffic_light_detector.pt  →  classes: {0: 'green', 1: 'red', 2: 'yellow'}
  - stopline_detector.pt       →  classes: {0: 'Stopline'}
  - yolov8x.pt (COCO)         →  classes: 2=car, 3=motorcycle, 5=bus, 7=truck
    (shared with wrong_side_detector — loaded once globally)

Models are loaded ONCE globally and reused for all requests.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
from ultralytics import YOLO

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Model paths & singletons
# ---------------------------------------------------------------------------
_MODELS_DIR = Path(__file__).resolve().parent.parent / "models"

_stopline_model: YOLO | None = None
_traffic_light_model: YOLO | None = None
_vehicle_model: YOLO | None = None

# COCO vehicle class IDs
VEHICLE_CLASSES = [2, 3, 5, 7]
VEHICLE_NAMES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}

# ---------------------------------------------------------------------------
# Actual class-name → signal-state mapping for traffic_light_detector.pt
# Verified:  {0: 'green', 1: 'red', 2: 'yellow'}
# ---------------------------------------------------------------------------
_SIGNAL_MAP: dict[str, str] = {
    "red": "RED",
    "red_light": "RED",
    "yellow": "YELLOW",
    "yellow_light": "YELLOW",
    "green": "GREEN",
    "green_light": "GREEN",
}


def _get_stopline_model() -> YOLO:
    global _stopline_model
    if _stopline_model is None:
        _stopline_model = YOLO(str(_MODELS_DIR / "stopline_detector.pt"))
        logger.info("Loaded stopline_detector.pt  classes=%s", _stopline_model.names)
    return _stopline_model


def _get_traffic_light_model() -> YOLO:
    global _traffic_light_model
    if _traffic_light_model is None:
        _traffic_light_model = YOLO(str(_MODELS_DIR / "traffic_light_detector.pt"))
        logger.info("Loaded traffic_light_detector.pt  classes=%s", _traffic_light_model.names)
    return _traffic_light_model


def _get_vehicle_model() -> YOLO:
    """Load yolov8x for COCO vehicle detection.
    
    Shared with wrong_side_detector — the singleton ensures it's loaded once.
    Falls back to auto-download if not present locally.
    """
    global _vehicle_model
    if _vehicle_model is None:
        model_path = _MODELS_DIR / "yolov8x.pt"
        if model_path.exists():
            _vehicle_model = YOLO(str(model_path))
        else:
            # Fall back to yolov8n (smaller, faster, always available)
            nano_path = _MODELS_DIR / "yolov8n.pt"
            if nano_path.exists():
                _vehicle_model = YOLO(str(nano_path))
            else:
                _vehicle_model = YOLO("yolov8n.pt")
        logger.info("Loaded vehicle model: %s", _vehicle_model.model_name if hasattr(_vehicle_model, 'model_name') else 'yolo')
    return _vehicle_model


# ═══════════════════════════════════════════════════════════════════════════
# Public API
# ═══════════════════════════════════════════════════════════════════════════

def evaluate_frame(frame: np.ndarray) -> dict[str, Any]:
    """Evaluate a single frame for traffic-signal violations.

    Pipeline
    --------
    1. Run ``traffic_light_detector.pt`` → determine signal state.
    2. If signal is NONE → return early (no enforcement possible).
    3. Run ``stopline_detector.pt`` → find the lowest stop line.
    4. If no stop line → return (can't evaluate crossing).
    5. If signal is GREEN → return (no violation possible).
    6. Run COCO vehicle model → detect vehicles.
    7. For each vehicle whose bottom edge is BELOW the stop line while
       signal is RED or YELLOW → flag violation.

    Returns
    -------
    dict with keys: signal_state, stopline_detected, stopline_bbox, violations
    """
    result: dict[str, Any] = {
        "signal_state": "NONE",
        "stopline_detected": False,
        "stopline_bbox": None,
        "violations": [],
    }

    # ------------------------------------------------------------------
    # Step 1 — Traffic Light Detection
    # ------------------------------------------------------------------
    tl_model = _get_traffic_light_model()
    tl_results = tl_model.predict(source=frame, verbose=False, conf=0.20)

    best_signal = "NONE"
    best_signal_conf = -1.0

    for r in tl_results:
        if r.boxes is None or len(r.boxes) == 0:
            continue
        names = r.names
        for box in r.boxes:
            cls_id = int(box.cls[0].item())
            name = names.get(cls_id, "")
            conf = float(box.conf[0].item())

            mapped_signal = _SIGNAL_MAP.get(name.lower())
            if mapped_signal is not None and conf > best_signal_conf:
                best_signal_conf = conf
                best_signal = mapped_signal

    result["signal_state"] = best_signal
    logger.info("Signal detection: state=%s  conf=%.3f", best_signal, best_signal_conf)

    # ------------------------------------------------------------------
    # Step 2 — Handle Missing Traffic Signals
    # ------------------------------------------------------------------
    if best_signal == "NONE":
        return result  # No signal → no enforcement

    # ------------------------------------------------------------------
    # Step 3 — Stop Line Detection
    # ------------------------------------------------------------------
    sl_model = _get_stopline_model()
    sl_results = sl_model.predict(source=frame, verbose=False, conf=0.20)

    lowest_stopline_y = -1
    best_sl_box: list[int] | None = None

    for r in sl_results:
        if r.boxes is None or len(r.boxes) == 0:
            continue
        for box in r.boxes:
            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
            bottom_y = y2
            if bottom_y > lowest_stopline_y:
                lowest_stopline_y = bottom_y
                best_sl_box = [x1, y1, x2, y2]

    if best_sl_box is None:
        logger.info("No stop line detected — skipping vehicle position check")
        return result

    result["stopline_detected"] = True
    result["stopline_bbox"] = best_sl_box
    logger.info("Stop line detected at y=%d  bbox=%s", lowest_stopline_y, best_sl_box)

    # ------------------------------------------------------------------
    # Step 4 — GREEN signal = no violation
    # ------------------------------------------------------------------
    if best_signal == "GREEN":
        return result

    # ------------------------------------------------------------------
    # Step 5 — Vehicle Detection (COCO model)
    # ------------------------------------------------------------------
    veh_model = _get_vehicle_model()
    veh_results = veh_model.predict(
        source=frame, classes=VEHICLE_CLASSES, verbose=False, conf=0.25
    )

    for r in veh_results:
        if r.boxes is None or len(r.boxes) == 0:
            continue
        for box in r.boxes:
            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
            vehicle_bottom_y = y2
            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())

            # ------------------------------------------------------------------
            # Step 6 — Violation Rule
            # ------------------------------------------------------------------
            if vehicle_bottom_y > lowest_stopline_y:
                violation_type = (
                    "Red-Light Violation" if best_signal == "RED"
                    else "Signal Violation"
                )
                veh_name = VEHICLE_NAMES.get(cls_id, "vehicle")
                result["violations"].append({
                    "violation_type": violation_type,
                    "signal_state": best_signal,
                    "vehicle_class": veh_name,
                    "vehicle_bbox": [x1, y1, x2, y2],
                    "confidence": conf,
                })
                logger.info(
                    "VIOLATION: %s — %s bottom_y=%d > stopline_y=%d",
                    violation_type, veh_name, vehicle_bottom_y, lowest_stopline_y,
                )

    return result
