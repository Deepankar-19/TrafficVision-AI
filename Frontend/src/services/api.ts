import { AnalysisResult, EvidenceRecord, Violation, VehicleDetection } from "../types";

// Mock delays
const delay = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

export const analyzeImage = async (file: File): Promise<AnalysisResult> => {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_URL}/analyze`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    throw new Error(`Analysis failed: ${response.statusText}`);
  }

  const data = await response.json();

  const jobId = `job_${Math.random().toString(36).substr(2, 9)}`;
  
  let annotatedImageUrl = '';
  if (data.cloudinary_url) {
    annotatedImageUrl = data.cloudinary_url;
  } else if (data.annotated_image_path) {
    // Fallback to local
    const filename = data.annotated_image_path.split(/[\\/]/).pop();
    annotatedImageUrl = `${API_URL}/outputs/${filename}`;
  }

  const frontendDetections: VehicleDetection[] = [];
  const vehicleViolations: Violation[] = [];
  
  // Parse annotated video URL for video uploads
  let annotatedVideoUrl = '';
  if (data.annotated_video_url) {
    annotatedVideoUrl = `${API_URL}${data.annotated_video_url}`;
  }
  
  if (data.helmet_violation) {
    vehicleViolations.push({
      id: `v_${Math.random()}`,
      type: 'Helmet Non-Compliance',
      confidence: 0.95,
      severity: 'critical',
      explanation: 'Detected riders without safety helmets.',
      boundingBox: { x: 0, y: 0, width: 0, height: 0 }
    });
  }
  
  if (data.triple_riding) {
    vehicleViolations.push({
      id: `v_${Math.random()}`,
      type: 'Triple Riding',
      confidence: 0.90,
      severity: 'high',
      explanation: `Detected ${data.rider_count} persons on a single two-wheeler.`,
      boundingBox: { x: 0, y: 0, width: 0, height: 0 }
    });
  }

  if (data.seatbelt_violation) {
    vehicleViolations.push({
      id: `v_${Math.random()}`,
      type: 'Seatbelt Non-Compliance',
      confidence: 0.95,
      severity: 'high',
      explanation: 'Detected driver without a seatbelt.',
      boundingBox: { x: 0, y: 0, width: 0, height: 0 }
    });
  }

  if (data.wrong_side_violation) {
    vehicleViolations.push({
      id: `v_${Math.random()}`,
      type: 'Wrong-Side Driving',
      confidence: 0.95,
      severity: 'critical',
      explanation: 'Vehicle tracked moving opposite to traffic flow.',
      boundingBox: { x: 0, y: 0, width: 0, height: 0 }
    });
  }

  if (data.stop_line_violation) {
    vehicleViolations.push({
      id: `v_${Math.random()}`,
      type: 'Stop-Line Violation',
      confidence: 0.95,
      severity: 'medium',
      explanation: 'Vehicle tracked crossing the designated stop line.',
      boundingBox: { x: 0, y: 0, width: 0, height: 0 }
    });
  }

  if (data.red_light_violation) {
    vehicleViolations.push({
      id: `v_${Math.random()}`,
      type: 'Red-Light Violation',
      confidence: 0.95,
      severity: 'critical',
      explanation: 'Vehicle tracked crossing the stop line while traffic signal is RED.',
      boundingBox: { x: 0, y: 0, width: 0, height: 0 }
    });
  }

  if (data.signal_violation) {
    vehicleViolations.push({
      id: `v_${Math.random()}`,
      type: 'Signal Violation',
      confidence: 0.95,
      severity: 'high',
      explanation: 'Vehicle crossed the stop line while traffic signal is YELLOW.',
      boundingBox: { x: 0, y: 0, width: 0, height: 0 }
    });
  }

  // Determine vehicle type from the violations detected
  const detectedVehicleType: 'Car' | 'Motorcycle' | 'Unknown' = (() => {
    if (data.seatbelt_violation) return 'Car';
    if (data.helmet_violation || data.triple_riding) return 'Motorcycle';
    if (data.wrong_side_violation) return 'Unknown';
    // Default: if seatbelt model found something, it's a car
    return data.seatbelt_violation === false && !data.helmet_violation ? 'Car' : 'Motorcycle';
  })();

  frontendDetections.push({
    id: `det_${Math.random()}`,
    type: detectedVehicleType as 'Car' | 'Motorcycle' | 'Truck' | 'Bus' | 'Auto' | 'Unknown',
    confidence: 0.99,
    boundingBox: { x: 0, y: 0, width: 0, height: 0 },
    ocr: data.number_plate && data.number_plate !== 'UNKNOWN' ? {
      text: data.number_plate,
      confidence: data.ocr_confidence || 0.9,
      boundingBox: { x: 0, y: 0, width: 0, height: 0 }
    } : undefined,
    violations: vehicleViolations
  });

  return {
    jobId,
    status: 'completed',
    timestamp: new Date().toISOString(),
    originalImage: URL.createObjectURL(file),
    annotatedImage: annotatedImageUrl || URL.createObjectURL(file),
    annotatedVideo: annotatedVideoUrl || undefined,
    signalState: data.signal_state || 'NONE',
    stoplineDetected: data.stopline_detected || false,
    processingTimeMs: 1500,
    detections: frontendDetections
  };
};

export const mockAnalyzeImage = async (file: File): Promise<{ jobId: string; status: string }> => {
  await delay(800); // Network latency mock
  return {
    jobId: `job_${Math.random().toString(36).substr(2, 9)}`,
    status: "processing"
  };
};

export const mockPollJobStatus = async (jobId: string, pollCount: number): Promise<AnalysisResult> => {
  await delay(1000);
  
  if (pollCount < 3) {
    return {
      jobId,
      status: 'processing',
      timestamp: new Date().toISOString(),
      originalImage: '',
      detections: [],
      processingTimeMs: 0
    };
  }

  // After 3 polls, return completed mock data
  return {
    jobId,
    status: 'completed',
    timestamp: new Date().toISOString(),
    originalImage: 'https://images.unsplash.com/photo-1554223090-b1d5c2e36502?auto=format&fit=crop&q=80',
    annotatedImage: 'https://images.unsplash.com/photo-1554223090-b1d5c2e36502?auto=format&fit=crop&q=80', // Replace with an annotated version later if needed
    processingTimeMs: 2450,
    detections: [
      {
        id: 'det_1',
        type: 'Motorcycle',
        confidence: 0.98,
        boundingBox: { x: 120, y: 340, width: 200, height: 250 },
        ocr: {
          text: 'KA03 MN 5678',
          confidence: 0.95,
          boundingBox: { x: 150, y: 500, width: 100, height: 40 }
        },
        violations: [
          {
            id: 'viol_1',
            type: 'Helmet Non-Compliance',
            confidence: 0.99,
            severity: 'critical',
            explanation: 'Rider is not wearing a safety helmet. Head region fully exposed.',
            boundingBox: { x: 160, y: 350, width: 80, height: 80 }
          },
          {
            id: 'viol_2',
            type: 'Triple Riding',
            confidence: 0.88,
            severity: 'high',
            explanation: 'Detected 3 distinct persons on a single two-wheeler.',
            boundingBox: { x: 140, y: 350, width: 160, height: 200 }
          }
        ]
      }
    ]
  };
};

export const getEvidenceRecords = async (): Promise<EvidenceRecord[]> => {
  const response = await fetch(`${API_URL}/evidence`);
  if (!response.ok) {
    throw new Error('Failed to fetch evidence records');
  }
  return response.json();
};

export const getEvidenceById = async (id: string): Promise<EvidenceRecord> => {
  const response = await fetch(`${API_URL}/evidence/${id}`);
  if (!response.ok) {
    throw new Error('Failed to fetch evidence record');
  }
  return response.json();
};

export const updateEvidenceStatus = async (id: string, status: string): Promise<{ success: boolean; status: string }> => {
  const response = await fetch(`${API_URL}/evidence/${id}/status`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ status }),
  });
  if (!response.ok) {
    throw new Error('Failed to update status');
  }
  return response.json();
};
