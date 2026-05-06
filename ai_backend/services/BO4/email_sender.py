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


def _first_env(*names: str) -> str:
    for name in names:
        value = os.getenv(name)
        if value and value.strip():
            return value.strip()
    return ""

def send_email(to_email: str, subject: str, body: str,
               attachment_path: str = None, cc_emails: list = None) -> bool | str:

    sender_email = _first_env("EMAIL_SENDER", "EMAIL_USER", "SMTP_USER", "MAIL_USER", "GMAIL_USER")
    sender_password = _first_env(
        "EMAIL_PASSWORD",
        "EMAIL_PASS",
        "SMTP_PASSWORD",
        "SMTP_PASS",
        "MAIL_PASSWORD",
        "MAIL_PASS",
        "GMAIL_APP_PASSWORD",
    )
    smtp_host = _first_env("SMTP_HOST", "EMAIL_HOST", "MAIL_HOST") or "smtp.gmail.com"
    smtp_port_raw = _first_env("SMTP_PORT", "EMAIL_PORT", "MAIL_PORT") or "587"

    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        smtp_port = 587

    if not sender_email or not sender_password:
        return (
            "❌ Email config manquante (.env) - définissez EMAIL_SENDER et EMAIL_PASSWORD "
            "(ou EMAIL_USER / EMAIL_PASS, SMTP_USER / SMTP_PASSWORD, MAIL_USER / MAIL_PASS)."
        )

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
        server = smtplib.SMTP(smtp_host, smtp_port)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, all_recipients, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        return f"❌ erreur SMTP: {str(e)}"