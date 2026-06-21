"""
TrafficVision AI — Wrong-Side Driving Detector
==============================================
Uses ByteTrack and YOLO to trace vehicle trajectories, determines the
**majority traffic-flow direction** automatically, and flags any vehicle
moving consistently against that majority as wrong-side.

Key improvement over the previous version:
  - No hardcoded lanes or assumed directions.
  - Camera-agnostic: works regardless of road orientation.
  - Uses optical-flow-style majority voting across all tracked vehicles.

Outputs an annotated video with tracking bounding boxes for evidence.
"""

from __future__ import annotations

import logging
import uuid
import subprocess
import shutil
from pathlib import Path
from typing import Any
from collections import defaultdict

import cv2
import numpy as np
from ultralytics import YOLO

logger = logging.getLogger(__name__)

# COCO Classes: 2=car, 3=motorcycle, 5=bus, 7=truck
VEHICLE_CLASSES = [2, 3, 5, 7]

# Minimum number of tracked vehicles before we can establish a majority direction
MIN_VEHICLES_FOR_MAJORITY = 2

# How many consecutive frames a vehicle must move against the majority to confirm violation
CONSECUTIVE_FRAMES_REQUIRED = 5

# Minimum number of position samples before we judge a vehicle's direction
MIN_TRACK_LENGTH = 8

# Use YOLOv8x (Extra Large) for highest detection accuracy
_COCO_MODEL_PATH: Path = Path(__file__).resolve().parent.parent / "models" / "yolov8x.pt"
_OUTPUT_DIR: Path = Path(__file__).resolve().parent.parent / "outputs"
_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

_coco_model: YOLO | None = None


def _get_model() -> YOLO:
    global _coco_model
    if _coco_model is None:
        _coco_model = YOLO(str(_COCO_MODEL_PATH) if _COCO_MODEL_PATH.exists() else "yolov8x.pt")
    return _coco_model


def _reencode_to_h264(input_path: Path, output_path: Path) -> bool:
    """Re-encode a video to H.264/MP4 for browser compatibility using ffmpeg."""
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        try:
            import imageio_ffmpeg
            ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            pass

    if not ffmpeg_path:
        logger.warning("ffmpeg not found — cannot re-encode video for browser playback")
        return False

    try:
        cmd = [
            ffmpeg_path,
            "-y",
            "-i", str(input_path),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-an",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode == 0:
            logger.info("Re-encoded video to H.264: %s", output_path)
            return True
        else:
            logger.error("ffmpeg re-encode failed: %s", result.stderr)
            return False
    except Exception as e:
        logger.error("ffmpeg re-encode error: %s", e)
        return False


class WrongSideDetector:
    """Detect wrong-side driving using majority traffic-flow analysis."""

    def __init__(self, consecutive_frames_required: int = CONSECUTIVE_FRAMES_REQUIRED):
        self.track_history: dict[int, list[tuple[float, float]]] = defaultdict(list)
        self.violation_consecutive_counts: dict[int, int] = defaultdict(int)
        self.confirmed_violations: set[int] = set()
        self.consecutive_frames_required = consecutive_frames_required
        self.model = _get_model()

        # Majority-flow tracking
        self._vehicle_directions: dict[int, str] = {}  # track_id -> "LEFT" | "RIGHT"
        self._majority_direction: str | None = None     # computed dynamically

    def _compute_vehicle_direction(self, track_id: int) -> str:
        """Compute the overall horizontal direction for a tracked vehicle."""
        track = self.track_history[track_id]
        if len(track) < MIN_TRACK_LENGTH:
            return "STATIC"

        # Use the full trajectory to determine direction
        start_x = track[0][0]
        end_x = track[-1][0]
        dx = end_x - start_x

        # Use a small threshold relative to the track length
        threshold = max(15, len(track) * 1.5)

        if dx > threshold:
            return "RIGHT"
        elif dx < -threshold:
            return "LEFT"
        return "STATIC"

    def _update_majority_direction(self) -> None:
        """Recompute the majority traffic flow direction from all tracked vehicles."""
        left_count = 0
        right_count = 0

        for direction in self._vehicle_directions.values():
            if direction == "LEFT":
                left_count += 1
            elif direction == "RIGHT":
                right_count += 1

        total_moving = left_count + right_count
        if total_moving < MIN_VEHICLES_FOR_MAJORITY:
            self._majority_direction = None
            return

        if left_count > right_count:
            self._majority_direction = "LEFT"
        elif right_count > left_count:
            self._majority_direction = "RIGHT"
        else:
            # Equal — keep previous or None
            pass

    def _get_recent_direction(self, track_id: int, frame_width: int) -> str:
        """Get the recent (last N frames) movement direction for a vehicle."""
        track = self.track_history[track_id]
        if len(track) < 5:
            return "STATIC"

        # Use last 5 positions
        start_x = track[-5][0]
        end_x = track[-1][0]
        dx = end_x - start_x
        movement_threshold = max(10, frame_width * 0.01)

        if dx > movement_threshold:
            return "RIGHT"
        elif dx < -movement_threshold:
            return "LEFT"
        return "STATIC"

    def _annotate_frame(self, frame: np.ndarray, frame_details: list[dict]) -> np.ndarray:
        """Draw tracking bounding boxes, IDs, direction, and majority-flow info."""
        annotated = frame.copy()
        h, w = annotated.shape[:2]

        # Draw majority direction indicator at top
        if self._majority_direction:
            arrow = "→" if self._majority_direction == "RIGHT" else "←"
            label = f"TRAFFIC FLOW: {arrow} {self._majority_direction}"
            cv2.putText(annotated, label, (20, 35),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
        else:
            cv2.putText(annotated, "TRAFFIC FLOW: Analyzing...", (20, 35),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)

        for detail in frame_details:
            x1, y1, x2, y2 = detail["bbox"]
            track_id = detail["track_id"]
            direction = detail["direction"]
            is_wrong_side = detail["is_wrong_side"]

            # Red if violation, green otherwise
            color = (0, 0, 255) if is_wrong_side else (0, 255, 0)
            thickness = 3 if is_wrong_side else 2
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness)

            label = f"ID:{track_id} {direction}"
            if is_wrong_side:
                label += " WRONG SIDE!"

            # Draw label background
            (tw, th_t), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            cv2.rectangle(annotated, (x1, max(0, y1 - th_t - 10)),
                          (x1 + tw + 4, y1), color, -1)
            cv2.putText(annotated, label, (x1 + 2, max(th_t + 5, y1 - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

            # Draw track trail for violators
            if is_wrong_side and track_id in self.track_history:
                trail = self.track_history[track_id]
                for i in range(1, len(trail)):
                    pt1 = (int(trail[i - 1][0]), int(trail[i - 1][1]))
                    pt2 = (int(trail[i][0]), int(trail[i][1]))
                    cv2.line(annotated, pt1, pt2, (0, 0, 255), 2)

        return annotated

    def process_video(self, video_path: str | Path) -> dict[str, Any]:
        """Process an entire video to find wrong-side driving violations.

        Algorithm:
        1. Track all vehicles with ByteTrack.
        2. Continuously compute majority traffic-flow direction.
        3. Flag vehicles moving against the majority for N consecutive frames.
        """
        logger.info("Starting Wrong-Side Detection (majority-flow method)...")
        video_path = Path(video_path)

        # Open video for properties
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError(f"Could not open video: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps == 0 or np.isnan(fps):
            fps = 30.0
        frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()

        # Prepare output video writer
        unique_id = uuid.uuid4().hex[:8]
        raw_name = f"_raw_ws_{unique_id}_{video_path.stem}.avi"
        raw_path = _OUTPUT_DIR / raw_name
        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        out_fps = max(10.0, fps / 2.0)
        video_writer = cv2.VideoWriter(
            str(raw_path), fourcc, out_fps, (frame_width, frame_height)
        )

        if not video_writer.isOpened():
            logger.error("Failed to open VideoWriter with XVID, trying mp4v")
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            raw_name = f"_raw_ws_{unique_id}_{video_path.stem}.mp4"
            raw_path = _OUTPUT_DIR / raw_name
            video_writer = cv2.VideoWriter(
                str(raw_path), fourcc, out_fps, (frame_width, frame_height)
            )

        # Run YOLO tracking with ByteTrack
        results = self.model.track(
            source=str(video_path),
            tracker="bytetrack.yaml",
            classes=VEHICLE_CLASSES,
            stream=True,
            vid_stride=2,
            verbose=False,
            persist=True,
        )

        detected_violations: list[dict[str, Any]] = []
        best_evidence_frame = None
        best_evidence_details: list[dict] = []

        # Reset state
        self.track_history.clear()
        self.violation_consecutive_counts.clear()
        self.confirmed_violations.clear()
        self._vehicle_directions.clear()
        self._majority_direction = None

        for result in results:
            frame_w = result.orig_shape[1]
            current_frame_details: list[dict] = []
            frame_has_new_violation = False

            if result.boxes is None or result.boxes.id is None:
                video_writer.write(result.orig_img)
                continue

            boxes = result.boxes.xyxy.cpu().numpy()
            track_ids = result.boxes.id.cpu().numpy().astype(int)
            clss = result.boxes.cls.cpu().numpy().astype(int)
            confs = result.boxes.conf.cpu().numpy()

            for box, track_id, cls, conf in zip(boxes, track_ids, clss, confs):
                x1, y1, x2, y2 = box
                cx = (x1 + x2) / 2.0
                cy = (y1 + y2) / 2.0

                track = self.track_history[track_id]
                track.append((cx, cy))
                if len(track) > 60:
                    track.pop(0)

                # Update this vehicle's overall direction
                overall_dir = self._compute_vehicle_direction(track_id)
                if overall_dir != "STATIC":
                    self._vehicle_directions[track_id] = overall_dir

                # Get recent direction for frame-level annotation
                recent_dir = self._get_recent_direction(track_id, frame_w)

                is_wrong_side = False

                # Only check violations after majority is established
                if self._majority_direction and recent_dir != "STATIC":
                    if recent_dir != self._majority_direction:
                        self.violation_consecutive_counts[track_id] += 1
                    else:
                        # Moving with the flow — reset counter
                        self.violation_consecutive_counts[track_id] = 0

                if (self.violation_consecutive_counts[track_id]
                        >= self.consecutive_frames_required):
                    is_wrong_side = True
                    if track_id not in self.confirmed_violations:
                        self.confirmed_violations.add(track_id)
                        frame_has_new_violation = True
                        v_type = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}.get(
                            cls, "vehicle"
                        )
                        detected_violations.append({
                            "violation_type": "Wrong-Side Driving",
                            "vehicle_id": int(track_id),
                            "vehicle_type": v_type,
                            "direction": recent_dir,
                            "majority_direction": self._majority_direction,
                            "confidence": float(conf),
                            "bbox": [int(x1), int(y1), int(x2), int(y2)],
                        })

                current_frame_details.append({
                    "track_id": int(track_id),
                    "bbox": [int(x1), int(y1), int(x2), int(y2)],
                    "direction": recent_dir,
                    "is_wrong_side": is_wrong_side,
                })

            # Recompute majority direction after processing all vehicles in this frame
            self._update_majority_direction()

            # Annotate and write frame
            annotated_frame = self._annotate_frame(result.orig_img, current_frame_details)
            video_writer.write(annotated_frame)

            if frame_has_new_violation:
                best_evidence_frame = result.orig_img.copy()
                best_evidence_details = current_frame_details

        video_writer.release()
        logger.info("Finished tracking. Found %d wrong-side violations. Majority flow: %s",
                     len(detected_violations), self._majority_direction)

        # Re-encode to H.264 MP4
        final_name = f"annotated_ws_{unique_id}_{video_path.stem}.mp4"
        final_path = _OUTPUT_DIR / final_name

        if _reencode_to_h264(raw_path, final_path):
            try:
                raw_path.unlink()
            except Exception:
                pass
            output_video_path = str(final_path)
        else:
            logger.warning("H.264 re-encoding failed — falling back to raw video")
            if raw_path.suffix != ".mp4":
                fallback_mp4 = raw_path.with_suffix(".mp4")
                try:
                    raw_path.rename(fallback_mp4)
                    output_video_path = str(fallback_mp4)
                except Exception:
                    output_video_path = str(raw_path)
            else:
                output_video_path = str(raw_path)

        logger.info("Annotated video saved to %s", output_video_path)

        return {
            "violations": detected_violations,
            "evidence_frame": best_evidence_frame,
            "evidence_details": best_evidence_details,
            "annotated_video_path": output_video_path,
        }
