from database.db import query_db
from flask import request

def log_activity(user_id, action, details=""):
    """Records audit activity log in database"""
    ip_addr = request.remote_addr if request else "127.0.0.1"
    try:
        query_db(
            "INSERT INTO activity_logs (user_id, action, details, ip_address) VALUES (%s, %s, %s, %s)",
            (user_id, action, details, ip_addr),
            commit=True
        )
    except Exception as e:
        print(f"[ActivityLog Error]: {e}")

def create_notification(user_id, title, message, category="system"):
    """Inserts a notification record for a specific user"""
    try:
        query_db(
            "INSERT INTO notifications (user_id, title, message, category, is_read) VALUES (%s, %s, %s, %s, 0)",
            (user_id, title, message, category),
            commit=True
        )
    except Exception as e:
        print(f"[Notification Error]: {e}")
