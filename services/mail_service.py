from flask_mail import Mail, Message
from threading import Thread
import os

mail = Mail()

def send_async_email(app, msg):
    with app.app_context():
        try:
            # If mail username is not configured, log locally instead of crashing
            if not app.config.get('MAIL_USERNAME'):
                print(f"[GuardianCare Mail Simulation] To: {msg.recipients} | Subject: {msg.subject.encode('ascii', 'ignore').decode('ascii')} | Body: {len(msg.body)} chars")
                return
            mail.send(msg)
            print(f"[GuardianCare Mail Sent] Alert emailed to: {msg.recipients}")
        except Exception as e:
            print(f"[GuardianCare Mail Error]: {e}")

def trigger_alert_email(app, recipient_email, recipient_name, alert_type, elder_name, details):
    """Dispatches emergency email notification asynchronously"""
    if not recipient_email:
        return
        
    subject = f"[EMERGENCY GUARDIANCARE ALERT]: {alert_type} for {elder_name}"
    body = f"""Dear {recipient_name},

GUARDIANCARE AI EMERGENCY MONITORING ALERT
-----------------------------------------------------------
An emergency alert has been detected for: {elder_name}
Alert Type: {alert_type}
Status: Active Distress

Details:
{details}

Please immediately contact the elder or dispatch local emergency support.

GuardianCare AI Automated Safeguard System
Visit Dashboard: https://guardiancare.ai
"""
    msg = Message(subject=subject, recipients=[recipient_email], body=body)
    thr = Thread(target=send_async_email, args=(app, msg))
    thr.daemon = True
    thr.start()
