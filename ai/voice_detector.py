import re

# Emergency Trigger Keywords specified in requirements
EMERGENCY_KEYWORDS = [
    "help",
    "emergency",
    "save me",
    "doctor",
    "pain",
    "heart attack",
    "fall down",
    "fell",
    "can't breathe",
    "call 911",
    "call ambulance"
]

def analyze_speech_for_emergency(transcript_text):
    """
    Scans verbal transcript for critical emergency keywords.
    Returns:
        dict: {
            'is_emergency': bool,
            'matched_keywords': list of str,
            'confidence': float,
            'extracted_intent': str
        }
    """
    if not transcript_text:
        return {'is_emergency': False, 'matched_keywords': [], 'confidence': 0.0, 'extracted_intent': 'None'}

    cleaned = transcript_text.lower().strip()
    matched = []
    
    for kw in EMERGENCY_KEYWORDS:
        # Match word boundaries or substring phrases
        pattern = r'\b' + re.escape(kw) + r'\b'
        if re.search(pattern, cleaned) or kw in cleaned:
            matched.append(kw)

    is_emergency = len(matched) > 0
    confidence = min(0.6 + (len(matched) * 0.2), 0.99) if is_emergency else 0.0
    
    intent = "CRITICAL_DISTRESS" if any(w in matched for w in ["help", "save me", "emergency", "pain", "doctor"]) else "NORMAL"

    return {
        'is_emergency': is_emergency,
        'matched_keywords': list(set(matched)),
        'confidence': confidence,
        'extracted_intent': intent,
        'cleaned_text': cleaned
    }
