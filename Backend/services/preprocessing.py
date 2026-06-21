"""
TrafficVision AI — Image & Video Preprocessing
==============================================
Provides functions for enhancing image quality (adaptive CLAHE, gamma correction,
optional denoising) and extracting frames from videos.
"""

import cv2
import numpy as np
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


def _estimate_brightness(image: np.ndarray) -> float:
    """Estimate the average brightness of an image (0-255 scale).
    
    Uses the V channel of HSV for a perceptually meaningful brightness measure.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return float(np.mean(hsv[:, :, 2]))


def _estimate_noise_level(image: np.ndarray) -> float:
    """Estimate noise level using the Laplacian variance method.
    
    Lower values = smoother/less noisy. Higher values can indicate noise or edges.
    We use a normalized metric to decide if denoising is needed.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    return float(laplacian_var)


def _apply_gamma_correction(image: np.ndarray, gamma: float) -> np.ndarray:
    """Apply gamma correction to handle under/overexposed images.
    
    gamma < 1.0 → brightens dark images
    gamma > 1.0 → darkens bright images
    gamma = 1.0 → no change
    """
    inv_gamma = 1.0 / gamma
    table = np.array(
        [((i / 255.0) ** inv_gamma) * 255 for i in np.arange(0, 256)]
    ).astype("uint8")
    return cv2.LUT(image, table)


def _apply_adaptive_clahe(image: np.ndarray) -> np.ndarray:
    """Apply CLAHE with adaptive clipLimit based on image brightness.
    
    - Dark images (brightness < 80): higher clipLimit (3.0) for more contrast boost
    - Normal images (80-170): standard clipLimit (2.0)
    - Bright images (brightness > 170): lower clipLimit (1.5) to avoid washing out
    """
    brightness = _estimate_brightness(image)
    
    if brightness < 80:
        clip_limit = 3.0
        tile_size = (8, 8)
    elif brightness > 170:
        clip_limit = 1.5
        tile_size = (8, 8)
    else:
        clip_limit = 2.0
        tile_size = (8, 8)
    
    logger.debug("Image brightness: %.1f, using CLAHE clipLimit: %.1f", brightness, clip_limit)
    
    try:
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l_channel, a, b = cv2.split(lab)
        
        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_size)
        cl = clahe.apply(l_channel)
        
        limg = cv2.merge((cl, a, b))
        enhanced = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)
        return enhanced
    except Exception as e:
        logger.warning("Adaptive CLAHE failed: %s", e)
        return image


def _apply_denoising(image: np.ndarray) -> np.ndarray:
    """Apply fast non-local means denoising for noisy/night images.
    
    Uses moderate strength to reduce noise without losing too much detail.
    """
    try:
        denoised = cv2.fastNlMeansDenoisingColored(
            image,
            None,
            h=6,                # Filter strength for luminance (moderate)
            hForColorComponents=6,  # Filter strength for color
            templateWindowSize=7,
            searchWindowSize=21
        )
        return denoised
    except Exception as e:
        logger.warning("Denoising failed: %s", e)
        return image


def enhance_image(image: np.ndarray) -> np.ndarray:
    """Full adaptive image enhancement pipeline.
    
    Pipeline:
        1. Estimate brightness → apply gamma correction if needed
        2. Estimate noise → apply denoising for noisy images (e.g. night/low-light)
        3. Apply adaptive CLAHE (contrast enhancement with brightness-dependent clipLimit)
    
    This replaces the old fixed-parameter CLAHE with an intelligent pipeline.
    """
    try:
        # Step 1: Gamma correction for exposure normalization
        brightness = _estimate_brightness(image)
        
        if brightness < 70:
            # Underexposed (dark/night image) — brighten with gamma < 1
            gamma = 0.7
            logger.debug("Dark image detected (brightness=%.1f), applying gamma=%.1f", brightness, gamma)
            image = _apply_gamma_correction(image, gamma)
        elif brightness > 190:
            # Overexposed (very bright) — darken slightly with gamma > 1
            gamma = 1.3
            logger.debug("Bright image detected (brightness=%.1f), applying gamma=%.1f", brightness, gamma)
            image = _apply_gamma_correction(image, gamma)
        
        # Step 2: Denoising for noisy images (common in night/low-light CCTV)
        # Only apply if the image appears noisy AND is dark (night conditions)
        if brightness < 100:
            noise_level = _estimate_noise_level(image)
            if noise_level < 500:  # Low variance often indicates significant noise in dark images
                logger.debug("Noisy dark image detected (noise_level=%.1f), applying denoising", noise_level)
                image = _apply_denoising(image)
        
        # Step 3: Adaptive CLAHE
        enhanced = _apply_adaptive_clahe(image)
        
        return enhanced
    except Exception as e:
        logger.warning("Image enhancement pipeline failed: %s", e)
        return image


def extract_frames(video_path: Path, frame_rate: int = 1) -> list[np.ndarray]:
    """
    Extracts frames from a video at a specified frame_rate (frames per second).
    Each frame is enhanced through the full preprocessing pipeline.
    """
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Could not open video file: {video_path}")
        
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps == 0 or np.isnan(fps):
        fps = 30.0 # fallback
        
    frame_interval = int(round(fps / frame_rate))
    if frame_interval < 1:
        frame_interval = 1
        
    frames = []
    frame_count = 0
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
            
        if frame_count % frame_interval == 0:
            # Enhance each frame as we extract it
            enhanced_frame = enhance_image(frame)
            frames.append(enhanced_frame)
            
        frame_count += 1
        
    cap.release()
    logger.info("Extracted %d frames from video %s", len(frames), video_path.name)
    return frames
