import os
import sqlite3
import pymysql
from pymysql.cursors import DictCursor
from flask import g

DATABASE_URL = os.getenv("DATABASE_URL", "")
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DB = os.getenv("MYSQL_DATABASE", "guardiancare")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", 3306))
USE_SQLITE_FALLBACK = os.getenv("USE_SQLITE_FALLBACK", "True").lower() in ("true", "1", "yes")

SQLITE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guardiancare.db")

class DBConnection:
    """Unified Database connection supporting both MySQL and local SQLite fallback gracefully"""
    
    @staticmethod
    def get_connection():
        # Check if MySQL can connect
        if not USE_SQLITE_FALLBACK or os.getenv("FORCE_MYSQL", "False").lower() in ("true", "1"):
            return DBConnection._get_mysql_connection()
        
        try:
            conn = pymysql.connect(
                host=MYSQL_HOST,
                user=MYSQL_USER,
                password=MYSQL_PASSWORD,
                database=MYSQL_DB,
                port=MYSQL_PORT,
                charset='utf8mb4',
                cursorclass=DictCursor,
                autocommit=True,
                connect_timeout=2
            )
            return conn, "mysql"
        except Exception:
            # Fallback seamlessly to SQLite
            return DBConnection._get_sqlite_connection()

    @staticmethod
    def _get_mysql_connection():
        conn = pymysql.connect(
            host=MYSQL_HOST,
            user=MYSQL_USER,
            password=MYSQL_PASSWORD,
            database=MYSQL_DB,
            port=MYSQL_PORT,
            charset='utf8mb4',
            cursorclass=DictCursor,
            autocommit=True
        )
        return conn, "mysql"

    @staticmethod
    def _get_sqlite_connection():
        conn = sqlite3.connect(SQLITE_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn, "sqlite"

def get_db():
    if 'db' not in g:
        g.db, g.db_type = DBConnection.get_connection()
    return g.db, g.db_type

def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def query_db(query, args=(), one=False, commit=False):
    """
    Executes a database query seamlessly across MySQL and SQLite.
    Automatically maps placeholder syntax (%s vs ?)
    """
    conn, db_type = get_db()
    
    if db_type == "sqlite":
        # Convert %s to ?
        adapted_query = query.replace("%s", "?")
        cur = conn.cursor()
        cur.execute(adapted_query, args)
        if commit:
            conn.commit()
            last_id = cur.lastrowid
            cur.close()
            return last_id
        
        if query.strip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
            conn.commit()
            last_id = cur.lastrowid
            cur.close()
            return last_id

        rv = cur.fetchall()
        cur.close()
        res = [dict(row) for row in rv]
        return (res[0] if res else None) if one else res
    else:
        # MySQL
        with conn.cursor() as cur:
            cur.execute(query, args)
            if commit or query.strip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
                last_id = cur.lastrowid
                return last_id
            rv = cur.fetchall()
            return (rv[0] if rv else None) if one else rv

def init_db(app=None):
    """Initializes tables for SQLite if running in SQLite fallback mode, or creates MySQL tables if MySQL available."""
    conn, db_type = DBConnection.get_connection()
    if db_type == "sqlite":
        cur = conn.cursor()
        cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'elder',
            phone TEXT DEFAULT NULL,
            address TEXT DEFAULT NULL,
            profile_image TEXT DEFAULT 'default_user.png',
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS elder_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            age INTEGER NOT NULL DEFAULT 65,
            gender TEXT DEFAULT 'Male',
            blood_group TEXT DEFAULT 'O+',
            primary_caregiver_id INTEGER DEFAULT NULL,
            emergency_contact_name TEXT DEFAULT NULL,
            emergency_contact_phone TEXT DEFAULT NULL,
            emergency_contact_relation TEXT DEFAULT NULL,
            medical_history TEXT DEFAULT NULL,
            allergies TEXT DEFAULT NULL,
            liveness_timeout_sec INTEGER DEFAULT 30,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (primary_caregiver_id) REFERENCES users(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS caregiver_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            relation_type TEXT DEFAULT 'Family Member',
            assigned_elder_id INTEGER DEFAULT NULL,
            qualification_or_notes TEXT DEFAULT NULL,
            alert_email_enabled INTEGER DEFAULT 1,
            alert_sms_enabled INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (assigned_elder_id) REFERENCES users(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS health_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            elder_id INTEGER NOT NULL,
            systolic_bp INTEGER NOT NULL,
            diastolic_bp INTEGER NOT NULL,
            blood_sugar REAL NOT NULL,
            pulse_rate INTEGER NOT NULL,
            body_temp REAL DEFAULT 98.6,
            oxygen_spo2 INTEGER DEFAULT 98,
            notes TEXT DEFAULT NULL,
            recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS medicine_reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            elder_id INTEGER NOT NULL,
            medicine_name TEXT NOT NULL,
            dosage TEXT NOT NULL,
            schedule_time TEXT NOT NULL,
            frequency TEXT DEFAULT 'Daily',
            instructions TEXT DEFAULT 'Take with warm water after food',
            status TEXT DEFAULT 'active',
            last_status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS medicine_verifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            elder_id INTEGER NOT NULL,
            reminder_id INTEGER DEFAULT NULL,
            scanned_text TEXT NOT NULL,
            detected_medicine TEXT NOT NULL,
            status TEXT NOT NULL,
            compliance_status TEXT DEFAULT 'Taken',
            confidence_score REAL DEFAULT 0.0,
            image_path TEXT DEFAULT NULL,
            warning_message TEXT DEFAULT NULL,
            scanned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (reminder_id) REFERENCES medicine_reminders(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS emergency_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            elder_id INTEGER NOT NULL,
            alert_type TEXT NOT NULL,
            message TEXT NOT NULL,
            severity TEXT DEFAULT 'Critical',
            location TEXT DEFAULT 'Residence Room',
            status TEXT DEFAULT 'Active',
            acknowledged_by INTEGER DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved_at TIMESTAMP DEFAULT NULL,
            FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (acknowledged_by) REFERENCES users(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            category TEXT DEFAULT 'system',
            is_read INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER DEFAULT NULL,
            action TEXT NOT NULL,
            details TEXT DEFAULT NULL,
            ip_address TEXT DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS risk_predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            elder_id INTEGER NOT NULL,
            age INTEGER NOT NULL,
            systolic_bp INTEGER NOT NULL,
            diastolic_bp INTEGER NOT NULL,
            blood_sugar REAL NOT NULL,
            pulse_rate INTEGER NOT NULL,
            risk_level TEXT NOT NULL,
            risk_score REAL DEFAULT 0.0,
            recommendations TEXT NOT NULL,
            evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """)
        conn.commit()
        conn.close()
    else:
        # Schema already executed for MySQL via schema.sql or migrations
        conn.close()
