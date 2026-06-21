"""
TrafficVision AI — Visualization Service
========================================
Draws bounding boxes, labels, and violation details onto evidence images.
"""

from __future__ import annotations

import cv2
import numpy as np
from typing import Any

# ---------------------------------------------------------------------------
# Colour palette for annotation (BGR)
# ---------------------------------------------------------------------------
_COLOURS: dict[str, tuple[int, int, int]] = {
    "Plate":          (255, 200, 0),     # cyan-ish
    "WithHelmet":     (0, 255, 0),       # green
    "WithoutHelmet":  (0, 0, 255),       # red
}

_DEFAULT_COLOUR: tuple[int, int, int] = (255, 255, 255)

def annotate_image(
    image: np.ndarray,
    detections: list[dict[str, Any]],
    triple_riding_details: list[dict[str, Any]] | None = None,
    seatbelt_details: list[dict[str, Any]] | None = None,
    signal_result: dict[str, Any] | None = None
) -> np.ndarray:
    """Draw bounding boxes, labels, triple riding, and signal state info on a **copy** of *image*."""
    annotated = image.copy()

    # 1. Draw helmet and plate detections
    for det in detections:
        x1, y1, x2, y2 = det["bbox"]
        class_name = det["class_name"]
        confidence = det["confidence"]
        colour = _COLOURS.get(class_name, _DEFAULT_COLOUR)

        # Bounding box
        cv2.rectangle(annotated, (x1, y1), (x2, y2), colour, 2)

        # Label background
        label = f"{class_name} {confidence:.2f}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
        cv2.rectangle(annotated, (x1, y1 - th - 10), (x1 + tw + 4, y1), colour, -1)

        # Label text
        cv2.putText(
            annotated,
            label,
            (x1 + 2, y1 - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 0, 0),
            1,
            cv2.LINE_AA,
        )

    # 2. Draw triple riding details if available
    if triple_riding_details:
        for detail in triple_riding_details:
            bx1, by1, bx2, by2 = detail["bbox"]
            rider_count = detail["rider_count"]
            
            # Draw bike bounding box
            # To avoid overwriting helmet boxes completely, we use a different color
            cv2.rectangle(annotated, (bx1, by1), (bx2, by2), (255, 0, 255), 2) # Magenta for bike

            # Draw rider boxes
            for rider_box in detail["rider_boxes"]:
                rx1, ry1, rx2, ry2 = rider_box
                cv2.rectangle(annotated, (rx1, ry1), (rx2, ry2), (0, 165, 255), 2) # Orange for riders

            # Draw rider count label
            label = f"Bike {detail['bike_id']}: Riders={rider_count}"
            color = (0, 0, 255) if rider_count >= 3 else (0, 255, 255)
            
            # Offset the y position slightly if it overlaps with a helmet detection label
            cv2.putText(annotated, label, (bx1, max(30, by1 - 30)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

    # 3. Draw seatbelt details if available
    if seatbelt_details:
        for detail in seatbelt_details:
            cx1, cy1, cx2, cy2 = detail["vehicle_bbox"]
            cv2.rectangle(annotated, (cx1, cy1), (cx2, cy2), (255, 255, 0), 2) # Cyan for cars
            
            for driver in detail["driver_detections"]:
                dx1, dy1, dx2, dy2 = driver["bbox"]
                status = driver["status"]
                
                if status == "no-seatbelt":
                    color = (0, 0, 255) # Red
                    label = "No Seatbelt"
                else:
                    color = (0, 255, 0) # Green
                    label = "Seatbelt"
                    
                cv2.rectangle(annotated, (dx1, dy1), (dx2, dy2), color, 2)
                cv2.putText(annotated, label, (dx1, max(20, dy1 - 10)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    # 4. Draw signal and stopline details if available
    if signal_result and signal_result.get("signal_state") != "NONE":
        h, w = annotated.shape[:2]
        state = signal_result["signal_state"]

        # Colour for the signal state
        if state == "RED":
            sig_color = (0, 0, 255)
        elif state == "YELLOW":
            sig_color = (0, 200, 255)
        else:
            sig_color = (0, 255, 0)

        # -- Semi-transparent banner at the top --
        overlay = annotated.copy()
        cv2.rectangle(overlay, (0, 0), (w, 55), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.6, annotated, 0.4, 0, annotated)
        cv2.putText(annotated, f"SIGNAL: {state}", (15, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, sig_color, 3, cv2.LINE_AA)

        # -- Draw stop line as full-width horizontal line --
        if signal_result.get("stopline_detected") and signal_result.get("stopline_bbox"):
            sx1, sy1, sx2, sy2 = signal_result["stopline_bbox"]
            stop_y = (sy1 + sy2) // 2  # centre Y of the detection box
            cv2.line(annotated, (0, stop_y), (w, stop_y), (0, 255, 255), 3)
            cv2.putText(annotated, "STOP LINE", (15, stop_y - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2, cv2.LINE_AA)

        # -- Draw violation bounding boxes --
        for v in signal_result.get("violations", []):
            vx1, vy1, vx2, vy2 = v["vehicle_bbox"]
            cv2.rectangle(annotated, (vx1, vy1), (vx2, vy2), (0, 0, 255), 3)
            v_text = "RED LIGHT JUMP" if v["violation_type"] == "Red-Light Violation" else "SIGNAL VIOLATION"
            # Label background
            (tw, th), _ = cv2.getTextSize(f"VIOLATION: {v_text}", cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
            cv2.rectangle(annotated, (vx1, max(0, vy1 - th - 12)), (vx1 + tw + 6, vy1), (0, 0, 255), -1)
            cv2.putText(annotated, f"VIOLATION: {v_text}",
                        (vx1 + 3, max(th + 5, vy1 - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)

    return annotated

def annotate_wrong_side(image: np.ndarray, tracking_details: list[dict[str, Any]]) -> np.ndarray:
    """Draw bounding boxes, track IDs, and direction for wrong-side tracking."""
    annotated = image.copy()
    for detail in tracking_details:
        x1, y1, x2, y2 = detail["bbox"]
        track_id = detail["track_id"]
        direction = detail["direction"]
        is_wrong_side = detail["is_wrong_side"]
        
        # Red if violation, otherwise Green
        color = (0, 0, 255) if is_wrong_side else (0, 255, 0)
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        
        label = f"ID:{track_id} {direction}"
        if is_wrong_side:
            label += " WRONG SIDE!"
            
        cv2.putText(annotated, label, (x1, max(20, y1 - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                    
    return annotated
