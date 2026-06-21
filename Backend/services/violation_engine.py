"""
TrafficVision AI — Violation Engine
=====================================
Orchestrates the full analysis pipeline:

    Input image
        → Preprocessing (adaptive CLAHE, gamma, denoising)
        → YOLO detection (helmet_detector)
        → Triple Riding detection
        → Seatbelt detection
        → Identify violations (Helmet, TripleRiding, Seatbelt) with XOR logic
        → Crop detected plate region
        → OCR on plate crop (plate_ocr)
        → Generate annotated image with bounding boxes
        → Return structured violation report
"""

from __future__ import annotations

import logging
import uuid
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from services.helmet_detector import detect_objects
from services.plate_ocr import extract_plate_text
from services.triple_riding_detector import detect_triple_riding
from services.seatbelt_detector import detect_seatbelt_violations
from services.preprocessing import enhance_image
from services.visualization import annotate_image
from services.signal_detector import evaluate_frame

# ---------------------------------------------------------------------------
# Logger
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Directories
# ---------------------------------------------------------------------------
_OUTPUT_DIR: Path = Path(__file__).resolve().parent.parent / "outputs"
_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _overlap_ratio_box(inner_box: list[int], outer_box: list[int]) -> float:
    """Compute what fraction of the inner_box area falls inside outer_box."""
    ix1, iy1, ix2, iy2 = inner_box
    ox1, oy1, ox2, oy2 = outer_box

    inter_x1 = max(ix1, ox1)
    inter_y1 = max(iy1, oy1)
    inter_x2 = min(ix2, ox2)
    inter_y2 = min(iy2, oy2)

    if inter_x1 >= inter_x2 or inter_y1 >= inter_y2:
        return 0.0

    intersection = (inter_x2 - inter_x1) * (inter_y2 - inter_y1)
    inner_area = (ix2 - ix1) * (iy2 - iy1)
    return intersection / inner_area if inner_area > 0 else 0.0


def _determine_vehicle_context(
    seatbelt_result: dict[str, Any],
    triple_riding_result: dict[str, Any],
    image_shape: tuple[int, ...],
) -> str:
    """Determine whether the scene contains a CAR or a BIKE (or UNKNOWN).
    
    Decision hierarchy:
    1. If seatbelt model detected ANY driver/seatbelt region → definitely CAR
    2. If YOLO detected cars AND motorcycles → check if motorcycles are inside cars
       (hallucinated), if all motorcycles overlap with cars → CAR, else BIKE
    3. If YOLO detected ONLY cars (no motorcycles) → CAR
    4. If YOLO detected ONLY motorcycles (no cars) → BIKE
    5. If nothing detected → check car_bboxes count vs bike count
    
    For inside-car views (dashcam), YOLO often detects vehicles on the road outside
    the windshield. The seatbelt model firing is the strongest signal we have.
    
    Returns: "CAR", "BIKE", or "UNKNOWN"
    """
    has_seatbelt_detection = len(seatbelt_result.get("details", [])) > 0
    
    bike_details = triple_riding_result.get("details", [])
    car_bboxes = triple_riding_result.get("car_bboxes", [])
    
    has_bikes = len(bike_details) > 0
    has_cars = len(car_bboxes) > 0
    
    # Rule 1: Seatbelt model detection is the STRONGEST car signal
    # If the seatbelt model found a driver/no-seatbelt, this is definitively a car
    if has_seatbelt_detection:
        logger.info("Vehicle context: CAR (seatbelt model detected driver)")
        return "CAR"
    
    # Rule 2: If we have both cars and bikes, filter hallucinated motorcycles
    if has_bikes and has_cars:
        real_bikes = []
        for bike in bike_details:
            bike_bbox = bike["bbox"]
            overlaps_car = False
            for car_bbox in car_bboxes:
                if _overlap_ratio_box(bike_bbox, car_bbox) > 0.30:
                    overlaps_car = True
                    break
            if not overlaps_car:
                real_bikes.append(bike)
        
        if len(real_bikes) == 0:
            # All motorcycles were inside car bboxes → hallucinated
            logger.info("Vehicle context: CAR (all motorcycles overlap with cars)")
            return "CAR"
        else:
            # Some real motorcycles exist
            logger.info("Vehicle context: BIKE (%d real motorcycles after filtering)", len(real_bikes))
            return "BIKE"
    
    # Rule 3: Only cars, no bikes
    if has_cars and not has_bikes:
        logger.info("Vehicle context: CAR (only cars detected, no motorcycles)")
        return "CAR"
    
    # Rule 4: Only bikes, no cars
    if has_bikes and not has_cars:
        logger.info("Vehicle context: BIKE (only motorcycles detected)")
        return "BIKE"
    
    # Rule 5: Nothing detected by COCO model
    logger.info("Vehicle context: UNKNOWN (no vehicles detected)")
    return "UNKNOWN"


# ═══════════════════════════════════════════════════════════════════════════
# Violation checkers
# ═══════════════════════════════════════════════════════════════════════════

def _check_helmet_non_compliance(
    detections: list[dict[str, Any]],
    car_bboxes: list[list[int]],
    triple_riding_details: list[dict[str, Any]],
) -> list[str]:
    """Flag ``WithoutHelmet`` detection as a violation ONLY if:
    1. It is NOT inside any car (checked against both COCO car detections AND seatbelt vehicle boxes)
    2. It IS associated with a motorcycle (near one)
    """
    for det in detections:
        if det["class_name"] == "WithoutHelmet":
            hx1, hy1, hx2, hy2 = det["bbox"]
            h_cx = (hx1 + hx2) / 2
            h_cy = (hy1 + hy2) / 2
            
            # Check if this helmet detection is inside any car
            is_in_car = False
            for car_box in car_bboxes:
                cx1, cy1, cx2, cy2 = car_box
                if cx1 <= h_cx <= cx2 and cy1 <= h_cy <= cy2:
                    is_in_car = True
                    break
            
            if is_in_car:
                continue
                
            # It SHOULD be associated with a motorcycle (near it)
            on_motorcycle = False
            if not triple_riding_details:
                # If no bikes detected at all, don't flag helmet violation
                # (avoids false positives on pedestrians)
                pass
            else:
                for bike in triple_riding_details:
                    bx1, by1, bx2, by2 = bike["bbox"]
                    # Expand bike box upwards by a lot to catch heads sitting on the bike
                    bx1_exp = bx1 - 30
                    by1_exp = by1 - 200 
                    bx2_exp = bx2 + 30
                    by2_exp = by2 + 50
                    if bx1_exp <= h_cx <= bx2_exp and by1_exp <= h_cy <= by2_exp:
                        on_motorcycle = True
                        break
            
            if on_motorcycle:
                return ["Helmet Non-Compliance"]
                
    return []

# ═══════════════════════════════════════════════════════════════════════════
# Plate extraction helper
# ═══════════════════════════════════════════════════════════════════════════

def _crop_plate(
    image: np.ndarray,
    detections: list[dict[str, Any]],
) -> np.ndarray | None:
    """Return the cropped plate region with the highest confidence."""
    plate_dets = [d for d in detections if d["class_name"] == "Plate"]
    if not plate_dets:
        return None

    # Pick the plate with the highest confidence
    best_plate = max(plate_dets, key=lambda d: d["confidence"])
    x1, y1, x2, y2 = best_plate["bbox"]

    # Clamp to image boundaries
    h, w = image.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)

    crop = image[y1:y2, x1:x2]
    if crop.size == 0:
        logger.warning("Plate crop is empty (bbox may be invalid)")
        return None

    return crop

# ═══════════════════════════════════════════════════════════════════════════
# Public API
# ═══════════════════════════════════════════════════════════════════════════

def analyze_image(
    image_path: str | Path,
    save_annotated: bool = True,
) -> dict[str, Any]:
    """End-to-end analysis of a single traffic image.

    Returns
    -------
    dict[str, Any]
        {
            "helmet_violation": bool,
            "triple_riding": bool,
            "rider_count": int,
            "number_plate": str,
            "ocr_source": str,
            "ocr_confidence": float,
            "violations": list[str],
            "detections": list[dict],
            "annotated_image_path": str | None,
        }
    """
    image_path = Path(image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Input image not found: {image_path}")

    # ------------------------------------------------------------------
    # Step 0 — Preprocessing (Adaptive CLAHE + Gamma + Denoising)
    # ------------------------------------------------------------------
    raw_image = cv2.imread(str(image_path))
    if raw_image is None:
        raise ValueError(f"Could not read image: {image_path}")
    
    enhanced_image = enhance_image(raw_image)
    
    # Save enhanced image to a temp file for detectors that need a path
    temp_enhanced_path = _OUTPUT_DIR / f"_temp_enhanced_{uuid.uuid4().hex[:8]}.jpg"
    cv2.imwrite(str(temp_enhanced_path), enhanced_image)

    try:
        # ------------------------------------------------------------------
        # Step 1 — Helmet & Plate Detection (on enhanced image)
        # ------------------------------------------------------------------
        detections = detect_objects(temp_enhanced_path)
        logger.info("Helmet/Plate Detections: %s", detections)

        # ------------------------------------------------------------------
        # Step 2 — Seatbelt Detection (on enhanced image)
        # ------------------------------------------------------------------
        try:
            seatbelt_result = detect_seatbelt_violations(enhanced_image)
        except Exception as e:
            logger.error("Seatbelt detection failed: %s", e)
            seatbelt_result = {"is_violation": False, "details": []}

        # ------------------------------------------------------------------
        # Step 3 — Triple Riding & Vehicle Detection (on enhanced image)
        # ------------------------------------------------------------------
        try:
            triple_riding_result = detect_triple_riding(
                enhanced_image,
                seatbelt_details=seatbelt_result.get("details", [])
            )
        except Exception as e:
            logger.error("Triple riding detection failed: %s", e)
            triple_riding_result = {
                "is_violation": False,
                "max_rider_count": 0,
                "details": [],
                "car_bboxes": []
            }

        # ------------------------------------------------------------------
        # Step 4 — Determine Vehicle Context & Apply Violation Logic
        # ------------------------------------------------------------------
        violations: list[str] = []
        
        # Collect ALL car bboxes from both COCO detections and seatbelt detector
        all_car_bboxes = list(triple_riding_result.get("car_bboxes", []))
        for sb_detail in seatbelt_result.get("details", []):
            all_car_bboxes.append(sb_detail["vehicle_bbox"])
        
        # Use the new context determination function
        vehicle_context = _determine_vehicle_context(
            seatbelt_result, triple_riding_result, enhanced_image.shape
        )
        
        logger.info(
            "Vehicle context decision: %s | seatbelt_details=%d | bikes=%d | coco_cars=%d",
            vehicle_context,
            len(seatbelt_result.get("details", [])),
            len(triple_riding_result.get("details", [])),
            len(triple_riding_result.get("car_bboxes", []))
        )
        
        if vehicle_context == "BIKE":
            # BIKE DETECTED -> Suppress seatbelt, evaluate helmet & triple riding
            has_seatbelt_violation = False
            seatbelt_result["is_violation"] = False
            seatbelt_result["details"] = []
            
            # Filter out hallucinated motorcycles inside car bboxes before helmet check
            valid_bike_details = []
            for bike in triple_riding_result.get("details", []):
                bike_bbox = bike["bbox"]
                overlaps_car = False
                for car_bbox in all_car_bboxes:
                    if _overlap_ratio_box(bike_bbox, car_bbox) > 0.30:
                        overlaps_car = True
                        break
                if not overlaps_car:
                    valid_bike_details.append(bike)
            triple_riding_result["details"] = valid_bike_details
            
            helmet_vols = _check_helmet_non_compliance(
                detections, all_car_bboxes, valid_bike_details
            )
            violations.extend(helmet_vols)
            has_helmet_violation = len(helmet_vols) > 0
            
            # Re-check triple riding only with valid bikes
            has_triple_riding = any(
                bike.get("rider_count", 0) >= 3 for bike in valid_bike_details
            )
            if has_triple_riding:
                violations.append("Triple Riding")
                
        else:
            # CAR or UNKNOWN -> Suppress helmet & triple riding, evaluate seatbelt
            has_helmet_violation = False
            has_triple_riding = False
            
            has_seatbelt_violation = seatbelt_result.get("is_violation", False)
            if has_seatbelt_violation:
                violations.append("Seatbelt Non-Compliance")

        # ------------------------------------------------------------------
        # Step 5 — Plate OCR (use enhanced image for better OCR)
        # ------------------------------------------------------------------
        plate_crop = _crop_plate(enhanced_image, detections)
        
        if plate_crop is not None:
            ocr_result = extract_plate_text(plate_crop)
            vehicle_number = ocr_result.get("plate_number", "UNKNOWN")
            ocr_source = ocr_result.get("source", "none")
            ocr_confidence = ocr_result.get("confidence", 0.0)
        else:
            logger.info("No plate detected — skipping OCR")
            vehicle_number = "UNKNOWN"
            ocr_source = "none"
            ocr_confidence = 0.0

        # ------------------------------------------------------------------
        # Step 5.5 — Evaluate Red Light & Signal Violations
        # NOTE: We use raw_image (NOT enhanced_image) because CLAHE+gamma
        # distorts traffic light colours and kills detection accuracy.
        # ------------------------------------------------------------------
        try:
            signal_result = evaluate_frame(raw_image)
            logger.info(
                "Signal detection result: state=%s  stopline=%s  violations=%d",
                signal_result.get("signal_state"),
                signal_result.get("stopline_detected"),
                len(signal_result.get("violations", [])),
            )
            for sv in signal_result.get("violations", []):
                violations.append(sv["violation_type"])
        except Exception as e:
            logger.error("Signal detection failed: %s", e, exc_info=True)
            signal_result = {
                "signal_state": "NONE",
                "stopline_detected": False,
                "stopline_bbox": None,
                "violations": []
            }

        # ------------------------------------------------------------------
        # Step 6 — Annotated image
        # ------------------------------------------------------------------
        annotated_image_path: str | None = None

        if save_annotated:
            annotated = annotate_image(
                enhanced_image, detections,
                triple_riding_result["details"],
                seatbelt_result["details"],
                signal_result=signal_result
            )
            output_name = f"annotated_{uuid.uuid4().hex[:8]}_{image_path.stem}.jpg"
            output_path = _OUTPUT_DIR / output_name
            cv2.imwrite(str(output_path), annotated)
            annotated_image_path = str(output_path)
            logger.info("Annotated image saved to %s", output_path)

    finally:
        # Clean up temp enhanced file
        if temp_enhanced_path.exists():
            temp_enhanced_path.unlink()

    # ------------------------------------------------------------------
    # Step 7 — Build response
    # ------------------------------------------------------------------
    report: dict[str, Any] = {
        "helmet_violation": has_helmet_violation,
        "triple_riding": has_triple_riding,
        "seatbelt_violation": has_seatbelt_violation,
        "rider_count": triple_riding_result["max_rider_count"],
        "number_plate": vehicle_number,
        "ocr_source": ocr_source,
        "ocr_confidence": ocr_confidence,
        "violations": violations,
        "detections": detections,
        "annotated_image_path": annotated_image_path,
        "signal_state": signal_result.get("signal_state", "NONE"),
        "stopline_detected": signal_result.get("stopline_detected", False),
    }

    return report

def analyze_video(
    video_path: str | Path,
    save_annotated: bool = True,
) -> dict[str, Any]:
    """Extract frames from video, analyze each, and aggregate results."""
    from services.preprocessing import extract_frames
    from services.wrong_side_detector import WrongSideDetector
    from services.visualization import annotate_wrong_side
    
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Input video not found: {video_path}")
        
    aggregated_violations = set()
    best_annotated_path = None
    annotated_video_path = None
    
    # --- 1. Run tracking for wrong-side driving over the whole video ---
    try:
        ws_detector = WrongSideDetector()
        ws_results = ws_detector.process_video(video_path)
        if ws_results["violations"]:
            aggregated_violations.add("Wrong-Side Driving")
        
        # The wrong-side detector now produces an annotated video
        if ws_results.get("annotated_video_path"):
            annotated_video_path = ws_results["annotated_video_path"]
        
        # Also save a still frame as fallback evidence
        if ws_results["evidence_frame"] is not None and save_annotated:
            annotated_ws = annotate_wrong_side(
                ws_results["evidence_frame"],
                ws_results["evidence_details"]
            )
            output_name = f"annotated_ws_{uuid.uuid4().hex[:8]}_{video_path.stem}.jpg"
            output_path = _OUTPUT_DIR / output_name
            cv2.imwrite(str(output_path), annotated_ws)
            best_annotated_path = str(output_path)
    except Exception as e:
        logger.error(f"Wrong-side tracking failed: {e}")
        
        
    # --- 1.5. Dedicated signal violation detection on RAW video frames ---
    # We run this SEPARATELY from the per-frame analyze_image loop because
    # analyze_image applies enhance_image (CLAHE + gamma) which distorts
    # traffic-light colours and kills signal detection. Here we sample
    # raw frames directly and run evaluate_frame on them.
    best_signal_evidence_frame = None
    best_signal_result = None
    try:
        from services.signal_detector import evaluate_frame as _eval_signal
        
        cap = cv2.VideoCapture(str(video_path))
        if cap.isOpened():
            vid_fps = cap.get(cv2.CAP_PROP_FPS)
            if vid_fps == 0 or np.isnan(vid_fps):
                vid_fps = 30.0
            # Sample 2 frames per second for better coverage
            sample_interval = max(1, int(round(vid_fps / 2)))
            frame_idx = 0
            
            while True:
                ret, raw_frame = cap.read()
                if not ret:
                    break
                    
                if frame_idx % sample_interval == 0:
                    sig_result = _eval_signal(raw_frame)
                    sig_state = sig_result.get("signal_state", "NONE")
                    
                    logger.info(
                        "Video signal check frame %d: state=%s  stopline=%s  violations=%d",
                        frame_idx, sig_state,
                        sig_result.get("stopline_detected"),
                        len(sig_result.get("violations", [])),
                    )
                    
                    # Track the best signal state seen
                    if sig_state in ["RED", "YELLOW", "GREEN"]:
                        if best_signal_state == "NONE":
                            best_signal_state = sig_state
                        elif sig_state == "RED":
                            best_signal_state = "RED"
                        elif sig_state == "YELLOW" and best_signal_state == "GREEN":
                            best_signal_state = "YELLOW"
                    
                    if sig_result.get("stopline_detected"):
                        best_stopline_detected = True
                    
                    # If violations found, aggregate them
                    for sv in sig_result.get("violations", []):
                        aggregated_violations.add(sv["violation_type"])
                    
                    # Save evidence frame if this frame has violations
                    if sig_result.get("violations") and best_signal_evidence_frame is None:
                        best_signal_evidence_frame = raw_frame.copy()
                        best_signal_result = sig_result
                        
                frame_idx += 1
            
            cap.release()
            
            # Generate annotated evidence image from the best signal violation frame
            if best_signal_evidence_frame is not None and best_signal_result and save_annotated:
                from services.visualization import annotate_image as _annotate
                annotated_sig = _annotate(
                    best_signal_evidence_frame, [],
                    signal_result=best_signal_result
                )
                sig_output = _OUTPUT_DIR / f"annotated_signal_{uuid.uuid4().hex[:8]}_{video_path.stem}.jpg"
                cv2.imwrite(str(sig_output), annotated_sig)
                best_annotated_path = str(sig_output)
                logger.info("Signal violation evidence saved to %s", sig_output)
                
    except Exception as e:
        logger.error("Signal violation detection on video failed: %s", e, exc_info=True)
        
    # --- 2. Extract frames for other violations (Helmet, Triple, Seatbelt, OCR) ---
    frames = extract_frames(video_path, frame_rate=1)
    if not frames:
        raise ValueError("Could not extract any frames from the video")
        
    best_detections = []
    best_rider_count = 0
    best_ocr_confidence = -1.0
    best_plate = "UNKNOWN"
    best_ocr_source = "none"
    has_helmet = False
    has_triple = False
    has_seatbelt = False
    best_signal_state = "NONE"
    best_stopline_detected = False

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = Path(temp_dir)
        
        for i, frame in enumerate(frames):
            temp_frame_path = temp_dir_path / f"frame_{i}.jpg"
            cv2.imwrite(str(temp_frame_path), frame)
            
            try:
                report = analyze_image(temp_frame_path, save_annotated=save_annotated)
                
                # Aggregate violations
                if report["helmet_violation"]:
                    has_helmet = True
                if report["triple_riding"]:
                    has_triple = True
                if report.get("seatbelt_violation"):
                    has_seatbelt = True
                    
                aggregated_violations.update(report["violations"])
                best_rider_count = max(best_rider_count, report["rider_count"])
                
                # Track signal state and stopline
                current_signal = report.get("signal_state", "NONE")
                if current_signal in ["RED", "YELLOW", "GREEN"]:
                    if best_signal_state == "NONE":
                        best_signal_state = current_signal
                    elif current_signal == "RED":
                        best_signal_state = "RED"
                    elif current_signal == "YELLOW" and best_signal_state == "GREEN":
                        best_signal_state = "YELLOW"
                        
                if report.get("stopline_detected"):
                    best_stopline_detected = True
                
                # Keep the best plate and its frame's detections
                if report["ocr_confidence"] > best_ocr_confidence and report["number_plate"] != "UNKNOWN":
                    best_ocr_confidence = report["ocr_confidence"]
                    best_plate = report["number_plate"]
                    best_ocr_source = report["ocr_source"]
                    best_annotated_path = report["annotated_image_path"]
                    best_detections = report["detections"]
                    
                # If we still don't have a best annotated path but this one has one, store it as fallback
                elif best_annotated_path is None and report["annotated_image_path"]:
                     best_annotated_path = report["annotated_image_path"]
                     best_detections = report["detections"]
                     
            except Exception as e:
                logger.warning(f"Failed to analyze frame {i}: {e}")

    return {
        "helmet_violation": has_helmet,
        "triple_riding": has_triple,
        "seatbelt_violation": has_seatbelt,
        "wrong_side_violation": "Wrong-Side Driving" in aggregated_violations,
        "stop_line_violation": "Stop-Line Violation" in aggregated_violations,
        "red_light_violation": "Red-Light Violation" in aggregated_violations,
        "signal_violation": "Signal Violation" in aggregated_violations,
        "rider_count": best_rider_count,
        "number_plate": best_plate,
        "ocr_source": best_ocr_source,
        "ocr_confidence": max(0.0, best_ocr_confidence),
        "violations": list(aggregated_violations),
        "detections": best_detections,
        "annotated_image_path": best_annotated_path,
        "annotated_video_path": annotated_video_path,
        "signal_state": best_signal_state,
        "stopline_detected": best_stopline_detected,
    }
