# ai_backend/services/BO4/email_sender.py
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load from project root .env
project_root = Path(__file__).parent.parent.parent.parent
load_dotenv(project_root / ".env")

def send_email(to_email: str, subject: str, body: str,
               attachment_path: str = None, cc_emails: list = None) -> bool | str:

    sender_email    = os.getenv("EMAIL_SENDER")
    sender_password = os.getenv("EMAIL_PASSWORD")

    if not sender_email or not sender_password:
        return "❌ Email config manquante (.env)"

    cc_emails = cc_emails or []

    msg = MIMEMultipart()
    msg["Subject"] = subject
    msg["From"]    = sender_email
    msg["To"]      = to_email
    if cc_emails:
        msg["Cc"]  = ", ".join(cc_emails)

    msg.attach(MIMEText(body, "plain", "utf-8"))

    if attachment_path and os.path.exists(attachment_path):
        try:
            with open(attachment_path, "rb") as f:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", f"attachment; filename={os.path.basename(attachment_path)}")
            msg.attach(part)
        except Exception as e:
            return f"❌ erreur fichier: {str(e)}"

    try:
        all_recipients = [to_email] + cc_emails
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, all_recipients, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        return f"❌ erreur SMTP: {str(e)}"