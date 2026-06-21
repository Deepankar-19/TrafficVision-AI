"""
TrafficVision AI — FastAPI Backend
====================================
Entry-point for the traffic violation detection API.

Endpoints
---------
GET  /           → Health-check
POST /analyze    → Upload an image and receive a violation report

Run with:
    uvicorn main:app --reload
"""

from __future__ import annotations

import logging
import shutil
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

load_dotenv()

# Deferred import of analyze_image to prevent startup timeout on Render

# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------
app = FastAPI(
    title="TrafficVision AI",
    description=(
        "Automated Photo Identification and Classification "
        "for Traffic Violations Using Computer Vision — "
        "Flipkart Grid 7.0 Round 2"
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/outputs", StaticFiles(directory=str(Path(__file__).resolve().parent / "outputs")), name="outputs")

# ---------------------------------------------------------------------------
# Temporary upload directory
# ---------------------------------------------------------------------------
_UPLOAD_DIR: Path = Path(__file__).resolve().parent / "uploads"
_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════
# Endpoints
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Simple health-check endpoint."""
    return {"status": "running"}


@app.post("/analyze", tags=["Analysis"])
async def analyze(
    file: UploadFile = File(..., description="Traffic image to analyse"),
) -> dict[str, Any]:
    """Accept an uploaded image, run the full violation pipeline, and
    return a structured JSON report.

    Response shape::

        {
            "helmet_violation": true,
            "triple_riding": false,
            "rider_count": 2,
            "number_plate": "MH48BR4639",
            "ocr_source": "alpr",
            "ocr_confidence": 0.97,
            "violations": ["Helmet Non Compliance"],
            "detections": [...],
            "annotated_image_path": "outputs/annotated_xxx.jpg"
        }
    """
    # --- Validate content type ------------------------------------------------
    if file.content_type and not (file.content_type.startswith("image/") or file.content_type.startswith("video/")):
        raise HTTPException(
            status_code=400,
            detail=f"Expected an image or video file, got '{file.content_type}'.",
        )

    # --- Save uploaded file to a temporary location ---------------------------
    suffix = Path(file.filename).suffix if file.filename else ".jpg"
    temp_filename = f"{uuid.uuid4().hex}{suffix}"
    temp_path = _UPLOAD_DIR / temp_filename

    try:
        with temp_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        logger.info("Saved upload to %s", temp_path)
    except Exception as exc:
        logger.exception("Failed to save uploaded file")
        raise HTTPException(
            status_code=500,
            detail="Could not save uploaded file.",
        ) from exc

    # --- Run analysis ---------------------------------------------------------
    try:
        from services.violation_engine import analyze_image, analyze_video
        if file.content_type and file.content_type.startswith("video/"):
            report = analyze_video(temp_path)
        else:
            report = analyze_image(temp_path)
            
        # --- Upload to Cloudinary & Save to DB --------------------------------
        from services.storage import upload_evidence
        import database
        import datetime
        
        annotated_local_path = report.get("annotated_image_path")
        cloudinary_url = None
        if annotated_local_path and Path(annotated_local_path).exists():
            cloudinary_url = upload_evidence(annotated_local_path)
            if cloudinary_url:
                report["cloudinary_url"] = cloudinary_url
        
        # Handle annotated video for video uploads (wrong-side driving)
        annotated_video_local = report.get("annotated_video_path")
        if annotated_video_local and Path(annotated_video_local).exists():
            video_filename = Path(annotated_video_local).name
            report["annotated_video_url"] = f"/outputs/{video_filename}"
                
        violations = report.get("violations", [])
        if violations:
            job_id = "job_" + uuid.uuid4().hex[:8]
            database.insert_record({
                "id": job_id,
                "vehicleNumber": report.get("number_plate", "UNKNOWN"),
                "violationType": ", ".join(violations),
                "confidence": report.get("ocr_confidence", 0.95) if report.get("ocr_confidence", 0.0) > 0 else 0.95,
                "timestamp": datetime.datetime.now().isoformat(),
                "status": "Pending Review",
                "thumbnailUrl": cloudinary_url or "",
                "fullImageUrl": cloudinary_url or "",
                "location": "Camera 1 (Main Hub)",
                "cameraInfo": "CAM-MAIN-01"
            })
            
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Analysis failed")
        raise HTTPException(
            status_code=500,
            detail="An error occurred during image analysis.",
        ) from exc
    finally:
        # Clean up the temporary upload
        if temp_path.exists():
            temp_path.unlink()
            logger.info("Cleaned up temp file %s", temp_path)

    return JSONResponse(content=report)


@app.get("/evidence", tags=["Evidence"])
async def get_evidence():
    """Retrieve all stored evidence records from the database."""
    import database
    records = database.get_all_records()
    return JSONResponse(content=records)

from pydantic import BaseModel
class StatusUpdate(BaseModel):
    status: str

@app.put("/evidence/{evidence_id}/status", tags=["Evidence"])
async def update_evidence_status(evidence_id: str, status_update: StatusUpdate):
    import database
    success = database.update_record_status(evidence_id, status_update.status)
    if success:
        return JSONResponse(content={"success": True, "status": status_update.status})
    raise HTTPException(status_code=404, detail="Evidence not found")

@app.get("/evidence/{evidence_id}", tags=["Evidence"])
async def get_evidence_by_id(evidence_id: str):
    import database
    record = database.get_record_by_id(evidence_id)
    if record:
        return JSONResponse(content=record)
    raise HTTPException(status_code=404, detail="Evidence not found")
