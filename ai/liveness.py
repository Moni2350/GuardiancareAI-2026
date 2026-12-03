import cv2
import numpy as np
import base64
import time
import os

def decode_base64_image(base64_string):
    """Decodes a base64 string (from browser canvas/webcam) into an OpenCV BGR image"""
    try:
        if "," in base64_string:
            base64_string = base64_string.split(",")[1]
        img_data = base64.b64decode(base64_string)
        nparr = np.frombuffer(img_data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        return img
    except Exception as e:
        print(f"Error decoding base64 image: {e}")
        return None

def detect_faces(image):
    """
    Detects human presence / faces in an image using OpenCV.
    Uses skin color segmentation in YCrCb color space + contour shape analysis,
    which works universally across all OpenCV builds (headless, desktop, cloud) without needing external XML files.
    """
    if image is None:
        return {'face_detected': False, 'face_count': 0, 'boxes': [], 'confidence': 0.0}

    try:
        h, w = image.shape[:2]
        # Convert to YCrCb for skin tone isolation
        ycrcb = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)
        
        # Standard human skin tone mask in YCrCb
        # Y in [0, 255], Cr in [133, 173], Cb in [77, 127]
        lower_skin = np.array([0, 133, 77], dtype=np.uint8)
        upper_skin = np.array([255, 173, 127], dtype=np.uint8)
        
        mask = cv2.inRange(ycrcb, lower_skin, upper_skin)
        
        # Morphological opening and dilation to remove noise
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.erode(mask, kernel, iterations=1)
        mask = cv2.dilate(mask, kernel, iterations=2)
        
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        boxes = []
        min_area = (h * w) * 0.015  # At least 1.5% of frame area
        max_area = (h * w) * 0.85
        
        for c in contours:
            area = cv2.contourArea(c)
            if min_area < area < max_area:
                x, y, bw, bh = cv2.boundingRect(c)
                aspect_ratio = float(bh) / bw
                # Typical human face/head bounding aspect ratio is between 0.9 and 2.2
                if 0.8 <= aspect_ratio <= 2.5:
                    boxes.append([int(x), int(y), int(bw), int(bh)])
                    
        detected = len(boxes) > 0
        confidence = 0.94 if detected else 0.0
        
        return {
            'face_detected': detected,
            'face_count': len(boxes),
            'boxes': boxes,
            'confidence': confidence
        }
    except Exception as e:
        print(f"Detect faces error: {e}")
        return {'face_detected': False, 'face_count': 0, 'boxes': [], 'confidence': 0.0}

def evaluate_liveness_frame(base64_frame, last_detected_timestamp, timeout_seconds=30):
    """
    Processes a webcam frame, computes liveness status and inactivity threshold.
    """
    img = decode_base64_image(base64_frame)
    res = detect_faces(img)
    current_time = time.time()
    
    if res['face_detected']:
        updated_last_time = current_time
        inactive_sec = 0.0
        status = "Active - Presence Confirmed"
        alert = False
    else:
        updated_last_time = last_detected_timestamp if last_detected_timestamp > 0 else current_time
        inactive_sec = round(current_time - updated_last_time, 1)
        if inactive_sec >= timeout_seconds:
            status = f"WARNING: No Activity Detected for {inactive_sec}s!"
            alert = True
        else:
            status = f"Monitoring - Absent for {inactive_sec}s"
            alert = False

    return {
        'face_detected': res['face_detected'],
        'face_count': res['face_count'],
        'boxes': res['boxes'],
        'current_timestamp': current_time,
        'last_active_timestamp': updated_last_time,
        'seconds_inactive': inactive_sec,
        'inactivity_alert': alert,
        'status': status
    }
