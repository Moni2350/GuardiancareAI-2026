-- GuardianCare AI Database Schema
-- Database: guardiancare

CREATE DATABASE IF NOT EXISTS guardiancare CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE guardiancare;

-- 1. Users table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('elder', 'caregiver', 'admin') NOT NULL DEFAULT 'elder',
    phone VARCHAR(30) DEFAULT NULL,
    address TEXT DEFAULT NULL,
    profile_image VARCHAR(255) DEFAULT 'default_user.png',
    is_active TINYINT(1) DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- 2. Elder Profiles table
CREATE TABLE IF NOT EXISTS elder_profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    age INT NOT NULL DEFAULT 65,
    gender ENUM('Male', 'Female', 'Other') DEFAULT 'Male',
    blood_group VARCHAR(10) DEFAULT 'O+',
    primary_caregiver_id INT DEFAULT NULL,
    emergency_contact_name VARCHAR(120) DEFAULT NULL,
    emergency_contact_phone VARCHAR(30) DEFAULT NULL,
    emergency_contact_relation VARCHAR(50) DEFAULT NULL,
    medical_history TEXT DEFAULT NULL,
    allergies TEXT DEFAULT NULL,
    liveness_timeout_sec INT DEFAULT 30,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (primary_caregiver_id) REFERENCES users(id) ON DELETE SET NULL
);

-- 3. Caregiver Profiles table
CREATE TABLE IF NOT EXISTS caregiver_profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    relation_type VARCHAR(60) DEFAULT 'Family Member',
    assigned_elder_id INT DEFAULT NULL,
    qualification_or_notes TEXT DEFAULT NULL,
    alert_email_enabled TINYINT(1) DEFAULT 1,
    alert_sms_enabled TINYINT(1) DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (assigned_elder_id) REFERENCES users(id) ON DELETE SET NULL
);

-- 4. Health Records table (Vitals Tracking)
CREATE TABLE IF NOT EXISTS health_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    elder_id INT NOT NULL,
    systolic_bp INT NOT NULL,
    diastolic_bp INT NOT NULL,
    blood_sugar FLOAT NOT NULL,
    pulse_rate INT NOT NULL,
    body_temp FLOAT DEFAULT 98.6,
    oxygen_spo2 INT DEFAULT 98,
    notes TEXT DEFAULT NULL,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 5. Medicine Reminders table
CREATE TABLE IF NOT EXISTS medicine_reminders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    elder_id INT NOT NULL,
    medicine_name VARCHAR(150) NOT NULL,
    dosage VARCHAR(80) NOT NULL,
    schedule_time TIME NOT NULL,
    frequency ENUM('Daily', 'Twice Daily', 'Thrice Daily', 'Weekly', 'As Needed') DEFAULT 'Daily',
    instructions VARCHAR(255) DEFAULT 'Take with warm water after food',
    status ENUM('active', 'inactive') DEFAULT 'active',
    last_status ENUM('Pending', 'Taken', 'Missed', 'Delayed') DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 6. Medicine Verifications table (AI OCR Scan History & Compliance)
CREATE TABLE IF NOT EXISTS medicine_verifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    elder_id INT NOT NULL,
    reminder_id INT DEFAULT NULL,
    scanned_text TEXT NOT NULL,
    detected_medicine VARCHAR(150) NOT NULL,
    status ENUM('Correct Medicine', 'Wrong Medicine', 'Unknown Medicine') NOT NULL,
    compliance_status ENUM('Taken', 'Missed', 'Delayed') DEFAULT 'Taken',
    confidence_score FLOAT DEFAULT 0.0,
    image_path VARCHAR(255) DEFAULT NULL,
    warning_message TEXT DEFAULT NULL,
    scanned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (reminder_id) REFERENCES medicine_reminders(id) ON DELETE SET NULL
);

-- 7. Emergency Alerts table
CREATE TABLE IF NOT EXISTS emergency_alerts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    elder_id INT NOT NULL,
    alert_type ENUM('SOS Button', 'Voice Emergency', 'Inactivity/Liveness', 'Critical Vitals', 'Manual') NOT NULL,
    message TEXT NOT NULL,
    severity ENUM('Low', 'Medium', 'High', 'Critical') DEFAULT 'Critical',
    location VARCHAR(255) DEFAULT 'Residence Room',
    status ENUM('Active', 'Acknowledged', 'Resolved') DEFAULT 'Active',
    acknowledged_by INT DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP NULL DEFAULT NULL,
    FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (acknowledged_by) REFERENCES users(id) ON DELETE SET NULL
);

-- 8. Notifications table
CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(150) NOT NULL,
    message TEXT NOT NULL,
    category ENUM('emergency', 'medicine', 'health', 'system') DEFAULT 'system',
    is_read TINYINT(1) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 9. Activity Logs table
CREATE TABLE IF NOT EXISTS activity_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT DEFAULT NULL,
    action VARCHAR(100) NOT NULL,
    details TEXT DEFAULT NULL,
    ip_address VARCHAR(50) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- 10. Risk Predictions table
CREATE TABLE IF NOT EXISTS risk_predictions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    elder_id INT NOT NULL,
    age INT NOT NULL,
    systolic_bp INT NOT NULL,
    diastolic_bp INT NOT NULL,
    blood_sugar FLOAT NOT NULL,
    pulse_rate INT NOT NULL,
    risk_level ENUM('Low Risk', 'Medium Risk', 'High Risk') NOT NULL,
    risk_score FLOAT DEFAULT 0.0,
    recommendations TEXT NOT NULL,
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (elder_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Seed initial Admin User (Password: Admin@123)
-- bcrypt hash of 'Admin@123': $2b$12$Nq9b6uDq4/vj9XQW9K9Dkuo0eXkU4HkLd987Kjl9d5s0jR3j9r77u
INSERT IGNORE INTO users (id, name, email, password_hash, role, phone)
VALUES (1, 'System Administrator', 'admin@guardiancare.ai', '$2b$12$9iF8i4Q97b7uNf1p6W8a6O.yR1Vb4JzT1o7UqV8jI1G6K2V3q2b6K', 'admin', '+1-800-555-0199');
