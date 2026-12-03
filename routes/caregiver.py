from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from database.db import query_db
from routes.decorators import role_required
from services.audit_service import log_activity, create_notification

caregiver_bp = Blueprint('caregiver', __name__, url_prefix='/caregiver')

@caregiver_bp.route('/dashboard')
@role_required(['caregiver'])
def dashboard():
    user_id = session.get('user_id')

    # Get linked elders
    elders = query_db("""
        SELECT u.id, u.name, u.email, u.phone, ep.age, ep.blood_group, ep.emergency_contact_phone,
               (SELECT risk_level FROM risk_predictions WHERE elder_id = u.id ORDER BY evaluated_at DESC LIMIT 1) as latest_risk,
               (SELECT COUNT(*) FROM emergency_alerts WHERE elder_id = u.id AND status = 'Active') as active_alerts
        FROM users u
        JOIN elder_profiles ep ON u.id = ep.user_id
        WHERE ep.primary_caregiver_id = %s
    """, (user_id,))

    # Active Emergency alerts across assigned elders
    alerts = query_db("""
        SELECT ea.*, u.name as elder_name, u.phone as elder_phone
        FROM emergency_alerts ea
        JOIN elder_profiles ep ON ea.elder_id = ep.user_id
        JOIN users u ON ea.elder_id = u.id
        WHERE ep.primary_caregiver_id = %s
        ORDER BY ea.created_at DESC LIMIT 10
    """, (user_id,))

    # Today's adherence across assigned elders
    adherence = query_db("""
        SELECT mr.medicine_name, mr.schedule_time, mr.last_status, u.name as elder_name
        FROM medicine_reminders mr
        JOIN elder_profiles ep ON mr.elder_id = ep.user_id
        JOIN users u ON mr.elder_id = u.id
        WHERE ep.primary_caregiver_id = %s
        ORDER BY mr.schedule_time ASC LIMIT 10
    """, (user_id,))

    return render_template('caregiver/dashboard.html', elders=elders, alerts=alerts, adherence=adherence)

@caregiver_bp.route('/elder/<int:elder_id>')
@role_required(['caregiver'])
def elder_details(elder_id):
    user_id = session.get('user_id')

    # Verify link or allow caregiver access
    elder = query_db("""
        SELECT u.*, ep.* 
        FROM users u 
        JOIN elder_profiles ep ON u.id = ep.user_id 
        WHERE u.id = %s
    """, (elder_id,), one=True)

    if not elder:
        flash("Elder profile not found.", "warning")
        return redirect(url_for('caregiver.dashboard'))

    # Health records
    records = query_db("SELECT * FROM health_records WHERE elder_id = %s ORDER BY recorded_at DESC LIMIT 20", (elder_id,))
    
    # Medicines
    medicines = query_db("SELECT * FROM medicine_reminders WHERE elder_id = %s ORDER BY schedule_time ASC", (elder_id,))

    # Scan Verifications
    scans = query_db("""
        SELECT mv.*, mr.medicine_name as scheduled_name
        FROM medicine_verifications mv
        LEFT JOIN medicine_reminders mr ON mv.reminder_id = mr.id
        WHERE mv.elder_id = %s
        ORDER BY mv.scanned_at DESC LIMIT 10
    """, (elder_id,))

    # Risk predictions
    risks = query_db("SELECT * FROM risk_predictions WHERE elder_id = %s ORDER BY evaluated_at DESC LIMIT 5", (elder_id,))

    # Alerts
    alerts = query_db("SELECT * FROM emergency_alerts WHERE elder_id = %s ORDER BY created_at DESC", (elder_id,))

    return render_template(
        'caregiver/elder_details.html',
        elder=elder,
        records=records,
        medicines=medicines,
        scans=scans,
        risks=risks,
        alerts=alerts
    )

@caregiver_bp.route('/acknowledge-alert/<int:alert_id>', methods=['POST'])
@role_required(['caregiver'])
def acknowledge_alert(alert_id):
    user_id = session.get('user_id')
    query_db("""
        UPDATE emergency_alerts 
        SET status = 'Acknowledged', acknowledged_by = %s 
        WHERE id = %s
    """, (user_id, alert_id), commit=True)

    log_activity(user_id, "Alert Acknowledged", f"Caregiver acknowledged Alert #{alert_id}")
    flash(f"Emergency Alert #{alert_id} acknowledged.", "info")
    return redirect(request.referrer or url_for('caregiver.dashboard'))

@caregiver_bp.route('/resolve-alert/<int:alert_id>', methods=['POST'])
@role_required(['caregiver'])
def resolve_alert(alert_id):
    user_id = session.get('user_id')
    query_db("""
        UPDATE emergency_alerts 
        SET status = 'Resolved', resolved_at = CURRENT_TIMESTAMP 
        WHERE id = %s
    """, (alert_id,), commit=True)

    log_activity(user_id, "Alert Resolved", f"Caregiver marked Alert #{alert_id} as resolved")
    flash(f"Alert #{alert_id} marked as resolved.", "success")
    return redirect(request.referrer or url_for('caregiver.dashboard'))
