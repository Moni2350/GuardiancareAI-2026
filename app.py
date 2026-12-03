import os
from flask import Flask, render_template, redirect, url_for, session
from config import Config
from database.db import close_db, init_db, query_db
from services.mail_service import mail
import bcrypt

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize extensions
    mail.init_app(app)

    # Teardown database cursor
    app.teardown_appcontext(close_db)

    # Register Blueprints
    from routes.auth import auth_bp
    from routes.elder import elder_bp
    from routes.caregiver import caregiver_bp
    from routes.admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(elder_bp)
    app.register_blueprint(caregiver_bp)
    app.register_blueprint(admin_bp)

    @app.route('/')
    def index():
        if 'user_id' in session:
            role = session.get('user_role')
            if role == 'admin':
                return redirect(url_for('admin.dashboard'))
            elif role == 'caregiver':
                return redirect(url_for('caregiver.dashboard'))
            else:
                return redirect(url_for('elder.dashboard'))
        return render_template('index.html')

    # Ensure DB schema and default admin exist
    with app.app_context():
        init_db()
        # Seed admin if absent
        admin = query_db("SELECT id FROM users WHERE email = %s", ('admin@guardiancare.ai',), one=True)
        if not admin:
            salt = bcrypt.gensalt()
            pw_hash = bcrypt.hashpw('Admin@123'.encode('utf-8'), salt).decode('utf-8')
            query_db(
                "INSERT INTO users (name, email, password_hash, role, phone) VALUES (%s, %s, %s, %s, %s)",
                ('Guardian Admin', 'admin@guardiancare.ai', pw_hash, 'admin', '+1-800-555-0199'),
                commit=True
            )

    return app

app = create_app()

if __name__ == '__main__':
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "True").lower() in ("true", "1")
    app.run(host='0.0.0.0', port=port, debug=debug)
