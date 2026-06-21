# TrafficVision AI 🚦

TrafficVision AI is an end-to-end intelligent traffic violation detection platform that leverages Computer Vision, Deep Learning, and Real-Time Analytics to automatically identify, classify, and document traffic offenses from images and video streams.

Built using **Next.js, FastAPI, YOLOv8, ByteTrack, EasyOCR, and SQLite**, the system provides a complete workflow from violation detection to evidence generation and dashboard-based monitoring.

## ✨ Features

### 🚨 Traffic Violation Detection

* Helmet Violation Detection
* Seatbelt Violation Detection
* Triple Riding Detection
* Wrong-Side Driving Detection
* Red-Light Jumping Detection
* Stop-Line Violation Detection
* Illegal Parking Detection

### 🔍 Vehicle Identification

* Automatic Number Plate Detection
* License Plate Recognition using OCR
* Vehicle Evidence Generation with Annotated Frames

### 🎥 Media Processing

* Image Analysis
* Video Analysis
* Frame Extraction & Tracking
* Violation Aggregation Across Multiple Frames

### 📊 Evidence Management

* Automatic Violation Logging
* Historical Evidence Dashboard
* Confidence Scores
* Timestamped Records
* Review Status Tracking

---

## 🏗️ System Architecture

### Frontend

* Next.js (React 18+)
* TypeScript
* Tailwind CSS
* Responsive Dashboard UI
* Real-Time Analysis Interface

### Backend

* FastAPI
* Asynchronous Processing
* Modular Violation Detection Services
* REST API Architecture

### AI Models

* Custom YOLOv8 Models
* ByteTrack Multi-Object Tracking
* EasyOCR for Number Plate Recognition
* Traffic Signal & Stop-Line Detection Models

### Database

* SQLite Evidence Repository
* Persistent Violation Storage
* Historical Query Support

---

## 🧠 Detection Pipeline

1. Upload Image or Video
2. Preprocess Frames (CLAHE & Gamma Correction where applicable)
3. Detect Vehicles, Riders, Signals, and Road Elements
4. Track Objects Across Frames using ByteTrack
5. Apply Violation-Specific Logic
6. Extract Vehicle Number Plates
7. Generate Annotated Evidence
8. Store Results in Database
9. Display Results on Dashboard

---

## 🚗 Supported Violations

| Violation           | Description                                                           |
| ------------------- | --------------------------------------------------------------------- |
| Helmet Violation    | Detects riders without helmets                                        |
| Seatbelt Violation  | Detects drivers not wearing seatbelts                                 |
| Triple Riding       | Flags motorcycles carrying 3 or more riders                           |
| Wrong-Side Driving  | Identifies vehicles moving against traffic flow                       |
| Red-Light Jumping   | Detects vehicles crossing during red or yellow signals                |
| Stop-Line Violation | Detects vehicles breaching stop lines at intersections                |
| Illegal Parking     | Detects vehicles remaining stationary beyond a configurable threshold |

---

## 📂 Project Structure

```bash
TrafficVision-AI/
│
├── frontend/          # Next.js application
├── backend/           # FastAPI server
│
├── services/
│   ├── helmet_detector.py
│   ├── seatbelt_detector.py
│   ├── triple_riding_detector.py
│   ├── wrong_side_detector.py
│   ├── signal_detector.py
│   ├── parking_detector.py
│   ├── plate_ocr.py
│   └── violation_engine.py
│
├── models/            # YOLO model weights
├── uploads/           # User uploaded files
├── outputs/           # Annotated outputs
├── database/          # SQLite storage
└── docs/
```

---

## 🎯 Key Highlights

* Multi-model AI pipeline optimized for traffic surveillance.
* Real-time and batch video analysis support.
* Automated evidence generation for enforcement workflows.
* Modular architecture enabling easy addition of new violation types.
* Scalable design suitable for smart city and intelligent transportation systems.

---

## 🚀 Future Enhancements

* Custom No-Parking Zone Configuration
* Vehicle Type Classification
* Speed Violation Detection
* Lane Discipline Monitoring
* Cloud Database Integration (PostgreSQL)
* Real-Time CCTV Stream Processing
* Automated Challan Generation
* Analytics & Heatmap Dashboard

---

## 🏆 Use Cases

* Smart City Traffic Monitoring
* Automated Traffic Enforcement
* Road Safety Analytics
* Law Enforcement Assistance
* Urban Mobility Research
* Intelligent Transportation Systems (ITS)

TrafficVision AI aims to reduce manual traffic monitoring efforts by providing a scalable, AI-powered platform capable of detecting violations, generating evidence, and supporting data-driven traffic management.
