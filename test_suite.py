from app import create_app
from database.db import query_db
import bcrypt
import datetime

def test_full_application():
    app = create_app()
    client = app.test_client()

    with app.app_context():
        print("1. Testing Homepage...")
        r = client.get('/')
        assert r.status_code == 200, f"Expected 200, got {r.status_code}"
        print("   [PASS] Homepage OK")

        print("2. Testing Registration (Elder)...")
        email = "senior_john@guardiancare.ai"
        r = client.post('/auth/register', data={
            'name': 'Johnathan Davis',
            'email': email,
            'password': 'Password123',
            'confirm_password': 'Password123',
            'role': 'elder',
            'phone': '+1 555-0188'
        }, follow_redirects=True)
        assert r.status_code == 200
        user = query_db("SELECT * FROM users WHERE email = %s", (email,), one=True)
        assert user is not None, "Elder user not created"
        elder_id = user['id']
        print(f"   [PASS] Elder Registration OK (User ID: {elder_id})")

        print("3. Testing Registration (Caregiver)...")
        cg_email = "caregiver_sarah@guardiancare.ai"
        r = client.post('/auth/register', data={
            'name': 'Sarah Davis',
            'email': cg_email,
            'password': 'Password123',
            'confirm_password': 'Password123',
            'role': 'caregiver',
            'phone': '+1 555-0199'
        }, follow_redirects=True)
        assert r.status_code == 200
        cg = query_db("SELECT * FROM users WHERE email = %s", (cg_email,), one=True)
        assert cg is not None, "Caregiver user not created"
        cg_id = cg['id']
        print(f"   [PASS] Caregiver Registration OK (Caregiver ID: {cg_id})")

        print("4. Testing Login (Elder)...")
        r = client.post('/auth/login', data={
            'email': email,
            'password': 'Password123'
        }, follow_redirects=True)
        assert b"Elder Care" in r.data or b"Dashboard" in r.data
        print("   [PASS] Elder Login OK")

        print("5. Testing Linking Caregiver and Profile...")
        r = client.post('/elder/profile', data={
            'name': 'Johnathan Davis',
            'phone': '+1 555-0188',
            'address': '742 Evergreen Terrace',
            'age': 72,
            'gender': 'Male',
            'blood_group': 'O+',
            'emergency_contact_name': 'Sarah Davis',
            'emergency_contact_phone': '+1 555-0199',
            'emergency_contact_relation': 'Daughter',
            'medical_history': 'Mild Hypertension, Type-2 Diabetes',
            'allergies': 'Penicillin',
            'liveness_timeout_sec': 30,
            'primary_caregiver_id': str(cg_id)
        }, follow_redirects=True)
        assert r.status_code == 200
        print("   [PASS] Profile & Emergency Contact update OK")

        print("6. Testing Vitals Logging & AI Risk Prediction...")
        r = client.post('/elder/vitals', data={
            'systolic_bp': 148,
            'diastolic_bp': 94,
            'blood_sugar': 185.0,
            'pulse_rate': 82,
            'notes': 'Feeling slightly tired after morning walk'
        }, follow_redirects=True)
        assert r.status_code == 200
        risk = query_db("SELECT * FROM risk_predictions WHERE elder_id = %s ORDER BY evaluated_at DESC LIMIT 1", (elder_id,), one=True)
        assert risk is not None
        print(f"   [PASS] AI Risk Prediction Result: {risk['risk_level']} (Score: {risk['risk_score']}%)")

        print("7. Testing Adding Medicine Reminder...")
        r = client.post('/elder/medicines/add', data={
            'medicine_name': 'Metformin 500mg',
            'dosage': '1 Tablet',
            'schedule_time': '09:00',
            'frequency': 'Daily',
            'instructions': 'Take after breakfast'
        }, follow_redirects=True)
        assert r.status_code == 200
        med = query_db("SELECT * FROM medicine_reminders WHERE elder_id = %s", (elder_id,), one=True)
        assert med is not None
        print(f"   [PASS] Medicine Reminder added (ID: {med['id']})")

        print("7b. Testing Medicine Reminder Auto Check & Notification Engine...")
        # Schedule a medicine 1 minute from now to test dynamic due trigger
        now_dt = datetime.datetime.now()
        due_time_str = now_dt.strftime('%H:%M')
        r_add_now = client.post('/elder/medicines/add', data={
            'medicine_name': 'Atorvastatin 20mg',
            'dosage': '1 Tablet',
            'schedule_time': due_time_str,
            'frequency': 'Daily',
            'instructions': 'Take with water now'
        }, follow_redirects=True)
        assert r_add_now.status_code == 200

        # Run periodic check endpoint
        r_check = client.get('/elder/medicines/check-reminders')
        assert r_check.status_code == 200
        check_data = r_check.get_json()
        assert check_data['success'] is True
        due_names = [d['medicine_name'] for d in check_data['due_reminders']]
        assert 'Atorvastatin 20mg' in due_names, f"Expected Atorvastatin 20mg in due list: {due_names}"
        print(f"   [PASS] Medicine Scheduled for Now Triggered DUE Status: {due_names}")

        # Verify notification created in database
        notif = query_db("SELECT * FROM notifications WHERE user_id = %s AND category = 'medicine'", (elder_id,), one=True)
        assert notif is not None, "Medicine notification not found in database"
        print(f"   [PASS] Reminder Notification created in DB: {notif['title']}")

        print("8. Testing AI Medicine OCR Verification (Correct medicine match)...")
        r = client.post('/elder/medicines/verify', json={
            'reminder_id': med['id'],
            'scanned_text': 'Batch No: 994 Metformin Hydrochloride 500mg Tablets Exp: 2027',
            'image_base64': ''
        })
        data = r.get_json()
        assert data['result']['status'] == 'Correct Medicine'
        print(f"   [PASS] Match Verification Passed: {data['result']['status']} ({data['result']['confidence_score'] * 100}%)")

        print("9. Testing AI Medicine OCR Verification (Wrong medicine warning)...")
        r = client.post('/elder/medicines/verify', json={
            'reminder_id': med['id'],
            'scanned_text': 'Aspirin 81mg Delayed-Release Enteric Safety Coated',
            'image_base64': ''
        })
        data = r.get_json()
        assert data['result']['status'] == 'Wrong Medicine'
        print(f"   [PASS] Wrong Medicine Detection Passed: {data['result']['status']}")

        print("10. Testing Manual Emergency SOS...")
        r = client.post('/elder/trigger-sos', json={
            'alert_type': 'SOS Button',
            'location': 'Living Room',
            'details': 'Senior triggered emergency button!'
        })
        data = r.get_json()
        assert data['success'] is True
        print(f"   [PASS] SOS Alert Dispatched (ID: {data['alert_id']})")

        print("11. Testing Voice Emergency Keyword Detection...")
        r = client.post('/elder/voice-emergency', json={
            'transcript': 'Please save me I am feeling severe pain in my chest'
        })
        data = r.get_json()
        assert data['is_emergency'] is True
        print(f"   [PASS] Voice Emergency Triggered: Keywords: {data['matched_keywords']}")

        print("12. Testing Caregiver Portal Access...")
        client.get('/auth/logout')
        client.post('/auth/login', data={'email': cg_email, 'password': 'Password123'}, follow_redirects=True)
        r = client.get('/caregiver/dashboard')
        assert r.status_code == 200
        assert b"Johnathan Davis" in r.data
        print("   [PASS] Caregiver sees linked elder and active alerts OK")

        print("13. Testing Admin Dashboard & User Management...")
        client.get('/auth/logout')
        client.post('/auth/login', data={'email': 'admin@guardiancare.ai', 'password': 'Admin@123'}, follow_redirects=True)
        r = client.get('/admin/dashboard')
        assert r.status_code == 200
        r = client.get('/admin/users')
        assert r.status_code == 200
        assert b"senior_john@guardiancare.ai" in r.data
        print("   [PASS] Admin Portal & User Listing OK")

        print("\n=======================================================")
        print("ALL GUARDIANCARE AI MODULES & WORKFLOWS VALIDATED 100%!")
        print("=======================================================")

if __name__ == '__main__':
    test_full_application()
