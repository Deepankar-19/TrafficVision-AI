"""
TrafficVision AI — Cloudinary Storage Service
=============================================
Handles uploading evidence snapshots to Cloudinary and returning public URLs.
"""

import os
import logging
from pathlib import Path
import cloudinary
import cloudinary.uploader
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Load env in case it hasn't been loaded
load_dotenv()

_is_configured = False

def _configure_cloudinary():
    global _is_configured
    if _is_configured:
        return True
        
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
    api_key = os.getenv("CLOUDINARY_API_KEY")
    api_secret = os.getenv("CLOUDINARY_API_SECRET")
    
    if not cloud_name or not api_key or not api_secret:
        logger.warning("Cloudinary credentials not fully set in .env")
        return False
        
    cloudinary.config(
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret,
        secure=True
    )
    _is_configured = True
    return True

def upload_evidence(file_path: str | Path, folder: str = "traffic_evidence") -> str | None:
    """
    Uploads an image to Cloudinary and returns the secure URL.
    Returns None if upload fails or Cloudinary is not configured.
    """
    if not _configure_cloudinary():
        return None
        
    file_path_str = str(file_path)
    if not os.path.exists(file_path_str):
        logger.error(f"Cannot upload missing file: {file_path_str}")
        return None
        
    try:
        logger.info(f"Uploading {file_path_str} to Cloudinary...")
        response = cloudinary.uploader.upload(
            file_path_str,
            folder=folder,
            resource_type="auto"
        )
        secure_url = response.get("secure_url")
        logger.info(f"Upload successful: {secure_url}")
        return secure_url
    except Exception as e:
        logger.error(f"Cloudinary upload failed: {e}")
        return None
