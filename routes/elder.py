from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, current_app
from database.db import query_db
from routes.decorators import role_required
from services.audit_service import log_activity, create_notification
from services.mail_service import trigger_alert_email
from ai.risk_prediction import predict_health_risk
from ai.liveness import evaluate_liveness_frame
from ai.medicine_ocr import recognize_medicine_from_text
from ai.voice_detector import analyze_speech_for_emergency
import datetime
import os
import uuid

elder_bp = Blueprint('elder', __name__, url_prefix='/elder')

@elder_bp.route('/dashboard')
@role_required(['elder'])
def dashboard():
    user_id = session.get('user_id')
    
    # 1. Profile information
    elder_info = query_db("""
        SELECT u.*, ep.age, ep.gender, ep.blood_group, ep.emergency_contact_name, 
               ep.emergency_contact_phone, ep.emergency_contact_relation,
               ep.medical_history, ep.allergies, ep.liveness_timeout_sec,
               cg.name AS caregiver_name, cg.email AS caregiver_email, cg.phone AS caregiver_phone
        FROM users u
        LEFT JOIN elder_profiles ep ON u.id = ep.user_id
        LEFT JOIN users cg ON ep.primary_caregiver_id = cg.id
        WHERE u.id = %s
    """, (user_id,), one=True)

    # 2. Latest Vitals Record
    latest_vitals = query_db("""
        SELECT * FROM health_records 
        WHERE elder_id = %s 
        ORDER BY recorded_at DESC LIMIT 1
    """, (user_id,), one=True)

    # 3. Medicine Reminders for today
    reminders = query_db("""
        SELECT * FROM medicine_reminders 
        WHERE elder_id = %s AND status = 'active'
        ORDER BY schedule_time ASC
    """, (user_id,))

    # 4. Recent Emergency Alerts
    alerts = query_db("""
        SELECT * FROM emergency_alerts 
        WHERE elder_id = %s 
        ORDER BY created_at DESC LIMIT 5
    """, (user_id,))

    # 5. Latest AI Risk Prediction
    latest_risk = query_db("""
        SELECT * FROM risk_predictions 
        WHERE elder_id = %s 
        ORDER BY evaluated_at DESC LIMIT 1
    """, (user_id,), one=True)

    # 6. Unread Notifications Count
    unread_notifs = query_db("""
        SELECT COUNT(*) as count FROM notifications 
        WHERE user_id = %s AND is_read = 0
    """, (user_id,), one=True)['count']

    return render_template(
        'elder/dashboard.html',
        user=elder_info,
        vitals=latest_vitals,
        reminders=reminders,
        alerts=alerts,
        risk=latest_risk,
        unread_notifs=unread_notifs
    )

@elder_bp.route('/profile', methods=['GET', 'POST'])
@role_required(['elder'])
def profile():
    user_id = session.get('user_id')
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        age = int(request.form.get('age', 65))
        gender = request.form.get('gender', 'Male')
        blood_group = request.form.get('blood_group', 'O+')
        em_name = request.form.get('emergency_contact_name', '').strip()
        em_phone = request.form.get('emergency_contact_phone', '').strip()
        em_rel = request.form.get('emergency_contact_relation', '').strip()
        med_history = request.form.get('medical_history', '').strip()
        allergies = request.form.get('allergies', '').strip()
        liveness_timeout = int(request.form.get('liveness_timeout_sec', 30))
        caregiver_id = request.form.get('primary_caregiver_id')
        caregiver_id = int(caregiver_id) if caregiver_id and caregiver_id.isdigit() else None

        # Update User
        query_db(
            "UPDATE users SET name = %s, phone = %s, address = %s WHERE id = %s",
            (name, phone, address, user_id),
            commit=True
        )

        # Update Elder Profile
        query_db("""
            UPDATE elder_profiles 
            SET age = %s, gender = %s, blood_group = %s, emergency_contact_name = %s,
                emergency_contact_phone = %s, emergency_contact_relation = %s,
                medical_history = %s, allergies = %s, liveness_timeout_sec = %s,
                primary_caregiver_id = %s
            WHERE user_id = %s
        """, (age, gender, blood_group, em_name, em_phone, em_rel, med_history, allergies, liveness_timeout, caregiver_id, user_id), commit=True)

        log_activity(user_id, "Profile Updated", "Elder updated personal and emergency contact details")
        flash("Profile updated successfully!", "success")
        return redirect(url_for('elder.profile'))

    user_info = query_db("""
        SELECT u.*, ep.* 
        FROM users u 
        LEFT JOIN elder_profiles ep ON u.id = ep.user_id 
        WHERE u.id = %s
    """, (user_id,), one=True)
    
    # Caregivers list for selection
    caregivers = query_db("SELECT id, name, email, phone FROM users WHERE role = 'caregiver'")

    return render_template('elder/profile.html', user=user_info, caregivers=caregivers)

@elder_bp.route('/vitals', methods=['GET', 'POST'])
@role_required(['elder'])
def vitals():
    user_id = session.get('user_id')
    if request.method == 'POST':
        systolic = int(request.form.get('systolic_bp', 120))
        diastolic = int(request.form.get('diastolic_bp', 80))
        sugar = float(request.form.get('blood_sugar', 100))
        pulse = int(request.form.get('pulse_rate', 72))
        notes = request.form.get('notes', '').strip()

        # Insert vitals
        query_db("""
            INSERT INTO health_records (elder_id, systolic_bp, diastolic_bp, blood_sugar, pulse_rate, notes)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (user_id, systolic, diastolic, sugar, pulse, notes), commit=True)

        # Get elder age for risk evaluation
        profile = query_db("SELECT age FROM elder_profiles WHERE user_id = %s", (user_id,), one=True)
        age = profile['age'] if profile else 65

        # AI Health Risk Prediction
        risk_result = predict_health_risk(age, systolic, diastolic, sugar, pulse)
        recs_str = "\n".join(risk_result['recommendations'])

        query_db("""
            INSERT INTO risk_predictions (elder_id, age, systolic_bp, diastolic_bp, blood_sugar, pulse_rate, risk_level, risk_score, recommendations)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (user_id, age, systolic, diastolic, sugar, pulse, risk_result['risk_level'], risk_result['risk_score'], recs_str), commit=True)

        # If High Risk, trigger auto alert
        if risk_result['risk_level'] == 'High Risk':
            alert_id = query_db("""
                INSERT INTO emergency_alerts (elder_id, alert_type, message, severity, status)
                VALUES (%s, 'Critical Vitals', %s, 'High', 'Active')
            """, (user_id, f"High risk vitals recorded: BP {systolic}/{diastolic}, Sugar {sugar} mg/dL, Pulse {pulse} bpm."), commit=True)

            elder_user = query_db("SELECT name FROM users WHERE id = %s", (user_id,), one=True)
            caregiver = query_db("""
                SELECT u.email, u.name FROM users u 
                JOIN elder_profiles ep ON ep.primary_caregiver_id = u.id 
                WHERE ep.user_id = %s
            """, (user_id,), one=True)
            if caregiver:
                trigger_alert_email(
                    current_app._get_current_object(),
                    caregiver['email'],
                    caregiver['name'],
                    "Critical Vitals Spike",
                    elder_user['name'],
                    f"Blood Pressure: {systolic}/{diastolic} mmHg\nBlood Sugar: {sugar} mg/dL\nPulse: {pulse} bpm\nRecommendations: {recs_str}"
                )

        log_activity(user_id, "Health Vitals Added", f"Recorded BP {systolic}/{diastolic}, Sugar {sugar}, Pulse {pulse}")
        flash(f"Health vitals recorded! AI Risk Assessment: {risk_result['risk_level']}", "success")
        return redirect(url_for('elder.vitals'))

    # Fetch history
    history = query_db("""
        SELECT * FROM health_records 
        WHERE elder_id = %s 
        ORDER BY recorded_at DESC LIMIT 30
    """, (user_id,))

    return render_template('elder/vitals.html', records=history)

@elder_bp.route('/vitals/chart-data')
@role_required(['elder', 'caregiver', 'admin'])
def vitals_chart_data():
    elder_id = request.args.get('elder_id', session.get('user_id'))
    records = query_db("""
        SELECT systolic_bp, diastolic_bp, blood_sugar, pulse_rate, recorded_at 
        FROM health_records 
        WHERE elder_id = %s 
        ORDER BY recorded_at ASC LIMIT 20
    """, (elder_id,))

    labels = [r['recorded_at'].strftime('%m-%d %H:%M') if hasattr(r['recorded_at'], 'strftime') else str(r['recorded_at']) for r in records]
    systolic = [r['systolic_bp'] for r in records]
    diastolic = [r['diastolic_bp'] for r in records]
    sugar = [r['blood_sugar'] for r in records]
    pulse = [r['pulse_rate'] for r in records]

    return jsonify({
        'labels': labels,
        'systolic': systolic,
        'diastolic': diastolic,
        'sugar': sugar,
        'pulse': pulse
    })

@elder_bp.route('/medicines')
@role_required(['elder'])
def medicines():
    user_id = session.get('user_id')
    reminders = query_db("SELECT * FROM medicine_reminders WHERE elder_id = %s ORDER BY schedule_time ASC", (user_id,))
    history = query_db("""
        SELECT mv.*, mr.medicine_name AS scheduled_name 
        FROM medicine_verifications mv 
        LEFT JOIN medicine_reminders mr ON mv.reminder_id = mr.id 
        WHERE mv.elder_id = %s 
        ORDER BY mv.scanned_at DESC LIMIT 15
    """, (user_id,))
    return render_template('elder/medicines.html', reminders=reminders, history=history)

@elder_bp.route('/medicines/add', methods=['POST'])
@role_required(['elder'])
def add_medicine():
    user_id = session.get('user_id')
    name = request.form.get('medicine_name', '').strip()
    dosage = request.form.get('dosage', '').strip()
    time_str = request.form.get('schedule_time', '09:00')
    frequency = request.form.get('frequency', 'Daily')
    instructions = request.form.get('instructions', '').strip()

    if not name or not dosage:
        flash("Medicine name and dosage are required.", "danger")
        return redirect(url_for('elder.medicines'))

    query_db("""
        INSERT INTO medicine_reminders (elder_id, medicine_name, dosage, schedule_time, frequency, instructions, status, last_status)
        VALUES (%s, %s, %s, %s, %s, %s, 'active', 'Pending')
    """, (user_id, name, dosage, time_str, frequency, instructions), commit=True)

    log_activity(user_id, "Medicine Added", f"Added reminder for {name}")
    flash(f"Medicine reminder for {name} added!", "success")
    return redirect(url_for('elder.medicines'))

@elder_bp.route('/medicines/delete/<int:reminder_id>', methods=['POST'])
@role_required(['elder'])
def delete_medicine(reminder_id):
    user_id = session.get('user_id')
    query_db("DELETE FROM medicine_reminders WHERE id = %s AND elder_id = %s", (reminder_id, user_id), commit=True)
    flash("Medicine reminder removed.", "info")
    return redirect(url_for('elder.medicines'))

@elder_bp.route('/medicines/verify', methods=['POST'])
@role_required(['elder'])
def verify_medicine():
    user_id = session.get('user_id')
    data = request.get_json() or {}
    reminder_id = data.get('reminder_id')
    scanned_text = data.get('scanned_text', '').strip()
    image_base64 = data.get('image_base64', '')

    reminder = query_db("SELECT * FROM medicine_reminders WHERE id = %s AND elder_id = %s", (reminder_id, user_id), one=True)
    prescribed_name = reminder['medicine_name'] if reminder else "Unknown Prescription"

    # AI Verification
    result = recognize_medicine_from_text(scanned_text, prescribed_name)
    compliance_status = 'Taken' if result['status'] == 'Correct Medicine' else 'Missed'

    # Save to verifications table
    verif_id = query_db("""
        INSERT INTO medicine_verifications (elder_id, reminder_id, scanned_text, detected_medicine, status, compliance_status, confidence_score, warning_message)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (user_id, reminder_id, scanned_text, result['detected_medicine'], result['status'], compliance_status, result['confidence_score'], result['warning_message']), commit=True)

    # Update reminder status
    if reminder_id:
        query_db("UPDATE medicine_reminders SET last_status = %s WHERE id = %s", (compliance_status, reminder_id), commit=True)

    log_activity(user_id, "Medicine Scanned", f"Verified {result['detected_medicine']} - Result: {result['status']}")

    return jsonify({
        'success': True,
        'verification_id': verif_id,
        'result': result
    })

@elder_bp.route('/medicines/mark-status/<int:reminder_id>', methods=['POST'])
@role_required(['elder'])
def mark_medicine_status(reminder_id):
    user_id = session.get('user_id')
    status = request.form.get('status', 'Taken')
    if request.is_json:
        data = request.get_json() or {}
        status = data.get('status', status)
    query_db("UPDATE medicine_reminders SET last_status = %s WHERE id = %s AND elder_id = %s", (status, reminder_id, user_id), commit=True)
    log_activity(user_id, "Medicine Status Updated", f"Marked reminder #{reminder_id} as {status}")
    if request.is_json:
        return jsonify({'success': True, 'status': status, 'reminder_id': reminder_id})
    flash(f"Medication marked as {status}.", "success")
    return redirect(request.referrer or url_for('elder.medicines'))

@elder_bp.route('/medicines/check-reminders')
@role_required(['elder'])
def check_medicine_reminders():
    user_id = session.get('user_id')
    reminders = query_db("""
        SELECT * FROM medicine_reminders 
        WHERE elder_id = %s AND status = 'active'
        ORDER BY schedule_time ASC
    """, (user_id,))

    now = datetime.datetime.now()
    current_minutes = now.hour * 60 + now.minute
    today_str = now.strftime('%Y-%m-%d')
    today_weekday = now.weekday()  # 0=Monday, 6=Sunday

    due_list = []
    missed_list = []

    for r in reminders:
        sched_val = r['schedule_time']
        freq = r.get('frequency', 'Daily')
        # Parse time string or datetime.time object
        if hasattr(sched_val, 'hour') and hasattr(sched_val, 'minute'):
            base_times = [(sched_val.hour, sched_val.minute)]
        else:
            try:
                parts = str(sched_val).split(':')
                base_times = [(int(parts[0]), int(parts[1]))]
            except Exception:
                base_times = [(9, 0)]

        # Expand frequency times
        # Daily: exact time
        # Twice Daily: base time + base time + 8 hours
        # Thrice Daily: base time + base time + 6 hours + base time + 12 hours
        # Weekly: base time if today is Sunday (or first scheduled day)
        # As Needed: available on demand
        schedule_slots = []
        base_h, base_m = base_times[0]
        if freq == 'Daily':
            schedule_slots.append((base_h, base_m))
        elif freq == 'Twice Daily':
            schedule_slots.append((base_h, base_m))
            schedule_slots.append(((base_h + 8) % 24, base_m))
        elif freq == 'Thrice Daily':
            schedule_slots.append((base_h, base_m))
            schedule_slots.append(((base_h + 6) % 24, base_m))
            schedule_slots.append(((base_h + 12) % 24, base_m))
        elif freq == 'Weekly':
            schedule_slots.append((base_h, base_m))
        elif freq == 'As Needed':
            schedule_slots.append((base_h, base_m))
        else:
            schedule_slots.append((base_h, base_m))

        current_status = r.get('last_status', 'Pending')

        # Check each slot against current time
        for (slot_h, slot_m) in schedule_slots:
            slot_minutes = slot_h * 60 + slot_m
            slot_time_str = f"{slot_h:02d}:{slot_m:02d}"

            # If current time is within +/- 15 minutes of scheduled time
            # and status is not 'Taken', it's DUE!
            diff = current_minutes - slot_minutes

            if 0 <= diff <= 15 and current_status not in ('Taken',):
                # Update status to Due if currently Pending
                if current_status == 'Pending':
                    query_db("UPDATE medicine_reminders SET last_status = 'Due' WHERE id = %s", (r['id'],), commit=True)
                    r['last_status'] = 'Due'
                    current_status = 'Due'

                # Check if notification already logged today for this reminder to prevent duplicates
                existing_notif = query_db("""
                    SELECT id FROM notifications 
                    WHERE user_id = %s AND category = 'medicine' 
                    AND title LIKE %s AND created_at >= %s
                """, (user_id, f"%{r['medicine_name']}%", f"{today_str} 00:00:00"), one=True)

                if not existing_notif:
                    msg = f"Time for {r['medicine_name']} ({r['dosage']}). Scheduled for {slot_time_str}. {r.get('instructions', '')}"
                    create_notification(user_id, f"Medicine Reminder: {r['medicine_name']}", msg, "medicine")
                    log_activity(user_id, "Medicine Due Alert", f"Alert triggered for {r['medicine_name']} scheduled at {slot_time_str}")

                due_list.append({
                    'id': r['id'],
                    'medicine_name': r['medicine_name'],
                    'dosage': r['dosage'],
                    'schedule_time': slot_time_str,
                    'frequency': freq,
                    'instructions': r.get('instructions', ''),
                    'last_status': 'Due',
                    'diff_minutes': diff
                })

            elif diff > 30 and current_status in ('Pending', 'Due'):
                # More than 30 minutes past schedule without being taken -> Mark as Missed
                query_db("UPDATE medicine_reminders SET last_status = 'Missed' WHERE id = %s", (r['id'],), commit=True)
                missed_list.append({
                    'id': r['id'],
                    'medicine_name': r['medicine_name'],
                    'dosage': r['dosage'],
                    'schedule_time': slot_time_str,
                    'last_status': 'Missed'
                })

    # Fetch updated unread notifications count
    unread_count = query_db("SELECT COUNT(*) as count FROM notifications WHERE user_id = %s AND is_read = 0", (user_id,), one=True)['count']

    return jsonify({
        'success': True,
        'current_time': now.strftime('%H:%M:%S'),
        'due_reminders': due_list,
        'missed_reminders': missed_list,
        'unread_notifications': unread_count
    })

@elder_bp.route('/liveness')
@role_required(['elder'])
def liveness():
    user_id = session.get('user_id')
    elder_prof = query_db("SELECT liveness_timeout_sec FROM elder_profiles WHERE user_id = %s", (user_id,), one=True)
    timeout = elder_prof['liveness_timeout_sec'] if elder_prof else 30
    return render_template('elder/liveness.html', timeout=timeout)

@elder_bp.route('/liveness/process-frame', methods=['POST'])
@role_required(['elder'])
def process_liveness_frame():
    user_id = session.get('user_id')
    data = request.get_json() or {}
    frame_b64 = data.get('frame', '')
    last_detected = float(data.get('last_detected', 0))
    timeout = int(data.get('timeout', 30))

    eval_result = evaluate_liveness_frame(frame_b64, last_detected, timeout)

    # If inactivity triggered, create emergency alert
    if eval_result['inactivity_alert']:
        # Avoid flood: check if active alert in last 2 minutes
        existing_alert = query_db("""
            SELECT id FROM emergency_alerts 
            WHERE elder_id = %s AND alert_type = 'Inactivity/Liveness' AND status = 'Active' 
            AND created_at >= NOW() - INTERVAL 2 MINUTE
        """, (user_id,), one=True) if current_app.config.get('MYSQL_HOST') else None

        if not existing_alert:
            msg_text = f"CRITICAL: Elder inactivity detected. No face or movement observed for over {eval_result['seconds_inactive']} seconds."
            query_db("""
                INSERT INTO emergency_alerts (elder_id, alert_type, message, severity, status)
                VALUES (%s, 'Inactivity/Liveness', %s, 'Critical', 'Active')
            """, (user_id, msg_text), commit=True)

            elder_user = query_db("SELECT name FROM users WHERE id = %s", (user_id,), one=True)
            caregiver = query_db("""
                SELECT u.email, u.name FROM users u 
                JOIN elder_profiles ep ON ep.primary_caregiver_id = u.id 
                WHERE ep.user_id = %s
            """, (user_id,), one=True)
            if caregiver:
                trigger_alert_email(
                    current_app._get_current_object(),
                    caregiver['email'],
                    caregiver['name'],
                    "Inactivity & Fall Risk Alert",
                    elder_user['name'],
                    msg_text
                )

    return jsonify(eval_result)

@elder_bp.route('/trigger-sos', methods=['POST'])
@role_required(['elder'])
def trigger_sos():
    user_id = session.get('user_id')
    data = request.get_json() or {}
    alert_type = data.get('alert_type', 'SOS Button')
    location = data.get('location', 'Home / Residence')
    details = data.get('details', 'Emergency SOS button triggered directly by elder.')

    alert_id = query_db("""
        INSERT INTO emergency_alerts (elder_id, alert_type, message, severity, location, status)
        VALUES (%s, %s, %s, 'Critical', %s, 'Active')
    """, (user_id, alert_type, details, location), commit=True)

    elder_user = query_db("SELECT name FROM users WHERE id = %s", (user_id,), one=True)
    caregiver = query_db("""
        SELECT u.email, u.name FROM users u 
        JOIN elder_profiles ep ON ep.primary_caregiver_id = u.id 
        WHERE ep.user_id = %s
    """, (user_id,), one=True)

    if caregiver:
        trigger_alert_email(
            current_app._get_current_object(),
            caregiver['email'],
            caregiver['name'],
            alert_type,
            elder_user['name'],
            f"Location: {location}\nDetails: {details}"
        )

    log_activity(user_id, "SOS Triggered", f"Alert #{alert_id} dispatched: {alert_type}")

    return jsonify({
        'success': True,
        'alert_id': alert_id,
        'message': 'EMERGENCY SOS BROADCASTED! Caregivers and emergency contacts notified.'
    })

@elder_bp.route('/voice-emergency', methods=['POST'])
@role_required(['elder'])
def voice_emergency():
    user_id = session.get('user_id')
    data = request.get_json() or {}
    transcript = data.get('transcript', '')

    analysis = analyze_speech_for_emergency(transcript)
    if analysis['is_emergency']:
        kw_str = ", ".join(analysis['matched_keywords'])
        msg = f"Voice emergency triggered! Keyword detected: '{kw_str}'. Transcript: '{transcript}'"
        alert_id = query_db("""
            INSERT INTO emergency_alerts (elder_id, alert_type, message, severity, status)
            VALUES (%s, 'Voice Emergency', %s, 'Critical', 'Active')
        """, (user_id, msg), commit=True)

        elder_user = query_db("SELECT name FROM users WHERE id = %s", (user_id,), one=True)
        caregiver = query_db("""
            SELECT u.email, u.name FROM users u 
            JOIN elder_profiles ep ON ep.primary_caregiver_id = u.id 
            WHERE ep.user_id = %s
        """, (user_id,), one=True)

        if caregiver:
            trigger_alert_email(
                current_app._get_current_object(),
                caregiver['email'],
                caregiver['name'],
                "Voice Distress Triggered",
                elder_user['name'],
                msg
            )
        
        log_activity(user_id, "Voice Emergency Detected", msg)
        return jsonify({
            'success': True,
            'is_emergency': True,
            'matched_keywords': analysis['matched_keywords'],
            'alert_id': alert_id,
            'message': f"Emergency distress keyword '{kw_str}' detected! Alert sent!"
        })

    return jsonify({
        'success': True,
        'is_emergency': False,
        'message': 'No emergency keyword detected.'
    })

@elder_bp.route('/alerts')
@role_required(['elder'])
def alerts():
    user_id = session.get('user_id')
    alerts = query_db("""
        SELECT * FROM emergency_alerts 
        WHERE elder_id = %s 
        ORDER BY created_at DESC
    """, (user_id,))
    return render_template('elder/alerts.html', alerts=alerts)

@elder_bp.route('/notifications')
@role_required(['elder'])
def notifications():
    user_id = session.get('user_id')
    notifs = query_db("SELECT * FROM notifications WHERE user_id = %s ORDER BY created_at DESC", (user_id,))
    query_db("UPDATE notifications SET is_read = 1 WHERE user_id = %s", (user_id,), commit=True)
    return render_template('elder/notifications.html', notifications=notifs)
