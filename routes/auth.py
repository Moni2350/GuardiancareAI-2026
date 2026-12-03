from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import bcrypt
from database.db import query_db
from services.audit_service import log_activity, create_notification

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        role = request.form.get('role', 'elder')
        phone = request.form.get('phone', '').strip()

        # Validation
        if not name or not email or not password:
            flash("Please fill in all required fields.", "danger")
            return render_template('auth/register.html')

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template('auth/register.html')

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template('auth/register.html')

        # Check existing user
        existing = query_db("SELECT id FROM users WHERE email = %s", (email,), one=True)
        if existing:
            flash("An account with this email already exists. Please log in.", "warning")
            return redirect(url_for('auth.login'))

        # Hash password with bcrypt
        salt = bcrypt.gensalt()
        pw_hash = bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

        # Insert user
        user_id = query_db(
            "INSERT INTO users (name, email, password_hash, role, phone) VALUES (%s, %s, %s, %s, %s)",
            (name, email, pw_hash, role, phone),
            commit=True
        )

        # Create associated role profile
        if role == 'elder':
            query_db(
                "INSERT INTO elder_profiles (user_id, age) VALUES (%s, %s)",
                (user_id, 68),
                commit=True
            )
            create_notification(user_id, "Welcome to GuardianCare AI", "Your elderly safety dashboard is active. Please complete your health profile.", "system")
        elif role == 'caregiver':
            query_db(
                "INSERT INTO caregiver_profiles (user_id) VALUES (%s)",
                (user_id,),
                commit=True
            )
            create_notification(user_id, "Welcome Caregiver", "Your GuardianCare Caregiver portal is ready. Link with an elder to start real-time monitoring.", "system")

        log_activity(user_id, "User Registered", f"New user registered with role {role}")
        flash("Registration successful! You may now log in.", "success")
        return redirect(url_for('auth.login'))

    return render_template('auth/register.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        user = query_db("SELECT * FROM users WHERE email = %s", (email,), one=True)

        if not user:
            flash("Invalid email or password.", "danger")
            return render_template('auth/login.html')

        # Verify password hash
        stored_hash = user['password_hash'].encode('utf-8')
        if bcrypt.checkpw(password.encode('utf-8'), stored_hash):
            if not user.get('is_active', 1):
                flash("Your account is deactivated. Please contact support.", "danger")
                return render_template('auth/login.html')

            # Populate session
            session.clear()
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_email'] = user['email']
            session['user_role'] = user['role']

            log_activity(user['id'], "User Login", f"Successful login for {user['email']}")

            flash(f"Welcome back, {user['name']}!", "success")
            if user['role'] == 'admin':
                return redirect(url_for('admin.dashboard'))
            elif user['role'] == 'caregiver':
                return redirect(url_for('caregiver.dashboard'))
            else:
                return redirect(url_for('elder.dashboard'))
        else:
            flash("Invalid email or password.", "danger")
            return render_template('auth/login.html')

    return render_template('auth/login.html')

@auth_bp.route('/logout')
def logout():
    uid = session.get('user_id')
    if uid:
        log_activity(uid, "User Logout", "Session ended")
    session.clear()
    flash("You have been securely logged out.", "info")
    return redirect(url_for('auth.login'))

@auth_bp.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not email or not new_password:
            flash("Please supply your email and new password.", "danger")
            return render_template('auth/reset_password.html')

        if new_password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template('auth/reset_password.html')

        user = query_db("SELECT id FROM users WHERE email = %s", (email,), one=True)
        if not user:
            # Prevent email enumeration or just notify cleanly
            flash("If the account exists, password has been updated successfully.", "info")
            return redirect(url_for('auth.login'))

        salt = bcrypt.gensalt()
        pw_hash = bcrypt.hashpw(new_password.encode('utf-8'), salt).decode('utf-8')
        query_db("UPDATE users SET password_hash = %s WHERE id = %s", (pw_hash, user['id']), commit=True)
        
        log_activity(user['id'], "Password Reset", "User successfully reset password")
        flash("Password has been reset successfully. Please log in with your new password.", "success")
        return redirect(url_for('auth.login'))

    return render_template('auth/reset_password.html')
