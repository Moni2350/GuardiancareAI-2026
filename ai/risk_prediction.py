def predict_health_risk(age, systolic_bp, diastolic_bp, blood_sugar, pulse_rate):
    """
    AI Health Risk Prediction based on clinical geriatric risk modeling.
    Inputs:
        age (int)
        systolic_bp (int)
        diastolic_bp (int)
        blood_sugar (float - mg/dL)
        pulse_rate (int - bpm)
    Returns:
        dict: {
            'risk_level': 'Low Risk' | 'Medium Risk' | 'High Risk',
            'risk_score': float (0.0 to 100.0),
            'risk_factors': list of str,
            'recommendations': list of str
        }
    """
    score = 0
    factors = []
    recommendations = []

    # 1. Blood Pressure evaluation (AHA guidelines)
    if systolic_bp >= 160 or diastolic_bp >= 100:
        score += 35
        factors.append(f"Severe Hypertension Stage 2 ({systolic_bp}/{diastolic_bp} mmHg)")
        recommendations.append("Immediate physician consultation recommended for dangerous blood pressure spike.")
    elif systolic_bp >= 140 or diastolic_bp >= 90:
        score += 20
        factors.append(f"Hypertension Stage 1 ({systolic_bp}/{diastolic_bp} mmHg)")
        recommendations.append("Reduce sodium intake, monitor BP twice daily, and verify anti-hypertensive medication.")
    elif systolic_bp >= 120 and diastolic_bp < 80:
        score += 8
        factors.append(f"Elevated Blood Pressure ({systolic_bp}/{diastolic_bp} mmHg)")
        recommendations.append("Maintain hydration and low-salt balanced diet.")
    elif systolic_bp < 90 or diastolic_bp < 60:
        score += 25
        factors.append(f"Hypotension - Dangerously Low BP ({systolic_bp}/{diastolic_bp} mmHg)")
        recommendations.append("Risk of dizziness or falling. Sit or lie down and hydrate immediately.")

    # 2. Blood Sugar evaluation (Fasting / Post-prandial standard bounds)
    if blood_sugar >= 250:
        score += 35
        factors.append(f"Severe Hyperglycemia ({blood_sugar} mg/dL)")
        recommendations.append("Urgent diabetic intervention: check ketone levels and consult endocrinologist.")
    elif blood_sugar >= 180:
        score += 20
        factors.append(f"High Blood Sugar ({blood_sugar} mg/dL)")
        recommendations.append("Monitor carbohydrate intake and verify insulin or diabetes medication timing.")
    elif blood_sugar < 70:
        score += 30
        factors.append(f"Hypoglycemia ({blood_sugar} mg/dL)")
        recommendations.append("Drink fruit juice or take fast-acting glucose tablets immediately to prevent fainting.")

    # 3. Pulse Rate evaluation (Geriatric resting heart rate)
    if pulse_rate > 110:
        score += 20
        factors.append(f"Tachycardia ({pulse_rate} bpm)")
        recommendations.append("Rest quietly and recheck pulse; consult cardiologist if persistent or accompanied by chest pain.")
    elif pulse_rate < 50:
        score += 20
        factors.append(f"Bradycardia ({pulse_rate} bpm)")
        recommendations.append("Monitor for dizziness or lethargy. Discuss heart rate with healthcare provider.")
    elif pulse_rate >= 90 or pulse_rate <= 55:
        score += 5

    # 4. Age factor weighting
    if age >= 80:
        score += 15
        factors.append(f"Advanced Geriatric Age ({age} years)")
    elif age >= 70:
        score += 10
    elif age >= 60:
        score += 5

    # Determine risk level based on aggregated score
    if score >= 45:
        risk_level = "High Risk"
        recommendations.insert(0, "🚨 High clinical vulnerability detected. Caregiver and doctor notification triggered.")
    elif score >= 20:
        risk_level = "Medium Risk"
        recommendations.insert(0, "⚠️ Moderate clinical risk. Close vitals tracking and adherence check advised.")
    else:
        risk_level = "Low Risk"
        recommendations.insert(0, "✅ Vitals are currently within stable baseline limits.")
        recommendations.append("Continue daily medication and gentle walking as permitted by doctor.")

    return {
        'risk_level': risk_level,
        'risk_score': round(min(score, 100.0), 1),
        'risk_factors': factors,
        'recommendations': recommendations
    }
