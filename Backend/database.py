"""
TrafficVision AI — SQLite Database
==================================
Manages local SQLite database for storing and retrieving evidence records.
"""

import sqlite3
import logging
from pathlib import Path
from typing import Any, List

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).resolve().parent / "database.db"

def _get_connection():
    # check_same_thread=False allows FastAPI async workers to use the same connection object securely
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the SQLite database and creates the tables if they don't exist."""
    try:
        conn = _get_connection()
        cursor = conn.cursor()
        
        # We store multiple violations per job as separate records, or as a single record with comma-separated violations.
        # Following the frontend EvidenceRecord structure:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS evidence_records (
                id TEXT PRIMARY KEY,
                vehicleNumber TEXT,
                violationType TEXT,
                confidence REAL,
                timestamp TEXT,
                status TEXT,
                thumbnailUrl TEXT,
                fullImageUrl TEXT,
                location TEXT,
                cameraInfo TEXT
            )
        ''')
        conn.commit()
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
    finally:
        conn.close()

def insert_record(record: dict[str, Any]):
    """Insert a new evidence record into the database."""
    try:
        conn = _get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO evidence_records 
            (id, vehicleNumber, violationType, confidence, timestamp, status, thumbnailUrl, fullImageUrl, location, cameraInfo)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            record.get('id'),
            record.get('vehicleNumber', 'UNKNOWN'),
            record.get('violationType', 'Unknown Violation'),
            record.get('confidence', 0.0),
            record.get('timestamp'),
            record.get('status', 'Pending Review'),
            record.get('thumbnailUrl', ''),
            record.get('fullImageUrl', ''),
            record.get('location', 'Unknown Location'),
            record.get('cameraInfo', 'Unknown Camera')
        ))
        
        conn.commit()
        logger.info(f"Inserted record {record.get('id')} into database.")
    except Exception as e:
        logger.error(f"Failed to insert record: {e}")
    finally:
        conn.close()

def get_all_records() -> List[dict[str, Any]]:
    """Retrieve all evidence records, ordered by newest first."""
    try:
        conn = _get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM evidence_records ORDER BY timestamp DESC')
        rows = cursor.fetchall()
        
        # Convert sqlite3.Row objects to dicts
        return [dict(row) for row in rows]
    except Exception as e:
        logger.error(f"Failed to retrieve records: {e}")
        return []
    finally:
        conn.close()

def update_record_status(record_id: str, status: str) -> bool:
    """Update the status of an evidence record."""
    try:
        conn = _get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE evidence_records SET status = ? WHERE id = ?", (status, record_id))
        conn.commit()
        return cursor.rowcount > 0
    except Exception as e:
        logger.error(f"Failed to update status: {e}")
        return False
    finally:
        conn.close()

def get_record_by_id(record_id: str) -> dict[str, Any] | None:
    """Retrieve a single evidence record by its ID."""
    try:
        conn = _get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM evidence_records WHERE id = ?", (record_id,))
        row = cursor.fetchone()
        if row:
            return dict(row)
        return None
    except Exception as e:
        logger.error(f"Failed to fetch record {record_id}: {e}")
        return None
    finally:
        conn.close()

# Initialize on module load
init_db()
