from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from database.db import query_db
from routes.decorators import role_required
from services.audit_service import log_activity
import bcrypt

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.route('/dashboard')
@role_required(['admin'])
def dashboard():
    # Counts
    user_counts = query_db("SELECT role, COUNT(*) as count FROM users GROUP BY role")
    counts = {r['role']: r['count'] for r in user_counts}
    
    total_elders = counts.get('elder', 0)
    total_caregivers = counts.get('caregiver', 0)
    total_admins = counts.get('admin', 0)
    
    active_alerts_count = query_db("SELECT COUNT(*) as count FROM emergency_alerts WHERE status = 'Active'", one=True)['count']
    total_health_records = query_db("SELECT COUNT(*) as count FROM health_records", one=True)['count']
    total_scans = query_db("SELECT COUNT(*) as count FROM medicine_verifications", one=True)['count']

    # Recent alerts
    recent_alerts = query_db("""
        SELECT ea.*, u.name as elder_name 
        FROM emergency_alerts ea 
        JOIN users u ON ea.elder_id = u.id 
        ORDER BY ea.created_at DESC LIMIT 6
    """)

    # Recent Activity Logs
    recent_logs = query_db("""
        SELECT al.*, u.name as user_name, u.email as user_email
        FROM activity_logs al
        LEFT JOIN users u ON al.user_id = u.id
        ORDER BY al.created_at DESC LIMIT 10
    """)

    return render_template(
        'admin/dashboard.html',
        total_elders=total_elders,
        total_caregivers=total_caregivers,
        total_admins=total_admins,
        active_alerts_count=active_alerts_count,
        total_health_records=total_health_records,
        total_scans=total_scans,
        recent_alerts=recent_alerts,
        recent_logs=recent_logs
    )

@admin_bp.route('/users')
@role_required(['admin'])
def users():
    users_list = query_db("""
        SELECT u.*, 
               (CASE WHEN u.role = 'elder' THEN ep.age ELSE NULL END) as age
        FROM users u
        LEFT JOIN elder_profiles ep ON u.id = ep.user_id
        ORDER BY u.created_at DESC
    """)
    return render_template('admin/users.html', users=users_list)

@admin_bp.route('/users/toggle-status/<int:user_id>', methods=['POST'])
@role_required(['admin'])
def toggle_user_status(user_id):
    user = query_db("SELECT is_active FROM users WHERE id = %s", (user_id,), one=True)
    if user:
        new_status = 0 if user['is_active'] == 1 else 1
        query_db("UPDATE users SET is_active = %s WHERE id = %s", (new_status, user_id), commit=True)
        log_activity(session.get('user_id'), "User Status Changed", f"Toggled status for User #{user_id} to {new_status}")
        flash("User status updated.", "info")
    return redirect(url_for('admin.users'))

@admin_bp.route('/alerts')
@role_required(['admin'])
def alerts():
    alerts_list = query_db("""
        SELECT ea.*, u.name as elder_name, u.phone as elder_phone, ack.name as acknowledged_by_name
        FROM emergency_alerts ea
        JOIN users u ON ea.elder_id = u.id
        LEFT JOIN users ack ON ea.acknowledged_by = ack.id
        ORDER BY ea.created_at DESC
    """)
    return render_template('admin/alerts.html', alerts=alerts_list)

@admin_bp.route('/activity-logs')
@role_required(['admin'])
def activity_logs():
    logs = query_db("""
        SELECT al.*, u.name as user_name, u.email as user_email
        FROM activity_logs al
        LEFT JOIN users u ON al.user_id = u.id
        ORDER BY al.created_at DESC LIMIT 100
    """)
    return render_template('admin/activity_logs.html', logs=logs)
