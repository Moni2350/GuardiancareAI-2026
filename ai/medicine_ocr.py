import re

# Comprehensive dictionary of commonly prescribed medicines for seniors
COMMON_MEDICINES = [
    "Aspirin", "Metformin", "Atorvastatin", "Amlodipine", "Lisinopril",
    "Losartan", "Omeprazole", "Paracetamol", "Levothyroxine", "Metoprolol",
    "Simvastatin", "Pantoprazole", "Ciprofloxacin", "Azithromycin", "Amoxicillin",
    "Gabapentin", "Hydrochlorothiazide", "Furosemide", "Clopidogrel", "Insulin",
    "Alprazolam", "Sertraline", "Donepezil", "Memantine", "Calcium Carbonate",
    "Vitamin D3", "Glimepiride", "Telmisartan", "Rosuvastatin", "Digoxin"
]

def clean_and_normalize(text):
    """Normalizes string for robust OCR comparison"""
    return re.sub(r'[^a-zA-Z0-9\s]', ' ', text).lower().strip()

def recognize_medicine_from_text(scanned_text, prescribed_medicine_name):
    """
    Compares scanned OCR text against prescribed medicine name and database of common medicines.
    Returns:
        dict: {
            'status': 'Correct Medicine' | 'Wrong Medicine' | 'Unknown Medicine',
            'detected_medicine': str,
            'confidence_score': float,
            'warning_message': str or None
        }
    """
    norm_scanned = clean_and_normalize(scanned_text)
    norm_prescribed = clean_and_normalize(prescribed_medicine_name)
    
    # 1. Direct match with prescribed
    if norm_prescribed and norm_prescribed in norm_scanned:
        return {
            'status': 'Correct Medicine',
            'detected_medicine': prescribed_medicine_name,
            'confidence_score': 0.96,
            'warning_message': None
        }
    
    # Check word-level match for multi-word medicines
    prescribed_tokens = [w for w in norm_prescribed.split() if len(w) > 3]
    if prescribed_tokens and any(t in norm_scanned for t in prescribed_tokens):
        return {
            'status': 'Correct Medicine',
            'detected_medicine': prescribed_medicine_name,
            'confidence_score': 0.88,
            'warning_message': None
        }

    # 2. Check if a different known medicine is found in scanned text
    detected_other = None
    for med in COMMON_MEDICINES:
        if med.lower() in norm_scanned:
            detected_other = med
            break
            
    if detected_other:
        # Detected a known medicine, but it doesn't match prescribed!
        return {
            'status': 'Wrong Medicine',
            'detected_medicine': detected_other,
            'confidence_score': 0.85,
            'warning_message': f"CRITICAL WARNING: Scanned '{detected_other}', but scheduled medication is '{prescribed_medicine_name}'! Please verify your prescription."
        }

    # 3. Check if any meaningful medicine-like string exists or unreadable
    tokens = [t for t in norm_scanned.split() if len(t) >= 4]
    if tokens:
        candidate = tokens[0].capitalize()
        return {
            'status': 'Unknown Medicine',
            'detected_medicine': candidate,
            'confidence_score': 0.45,
            'warning_message': f"Caution: Unverified packaging '{candidate}'. Could not confirm match with '{prescribed_medicine_name}'."
        }

    return {
        'status': 'Unknown Medicine',
        'detected_medicine': 'Unreadable Label',
        'confidence_score': 0.15,
        'warning_message': "Unable to read text on packaging. Please align the tablet strip clearly in good lighting and try again."
    }
