from functools import wraps
from flask import session, flash, redirect, url_for

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please sign in to access GuardianCare AI.", "warning")
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for('auth.login'))
            role = session.get('user_role')
            if role not in allowed_roles:
                flash("Unauthorized access: you do not have permission for this portal.", "danger")
                if role == 'elder':
                    return redirect(url_for('elder.dashboard'))
                elif role == 'caregiver':
                    return redirect(url_for('caregiver.dashboard'))
                elif role == 'admin':
                    return redirect(url_for('admin.dashboard'))
                return redirect(url_for('auth.login'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator
