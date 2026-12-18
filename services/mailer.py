"""
mailer.py - sends the reminder emails.

If SMTP_HOST is set in .env the email is really sent (for Gmail use
smtp.gmail.com, port 587 and an "App password").

If SMTP is NOT set, the email is saved as an .html file in python_service/outbox/
so you can still open it in a browser and see exactly what would be sent.
"""
import os
import re
import smtplib
import time
from email.message import EmailMessage

OUTBOX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outbox")


def send_email(to: str, subject: str, html: str, text: str) -> str:
    """Returns 'smtp' when really sent, or the path of the saved file in dev mode."""
    host = os.getenv("SMTP_HOST", "").strip()
    if not host:
        os.makedirs(OUTBOX, exist_ok=True)
        safe = re.sub(r"[^a-zA-Z0-9]+", "_", to)
        path = os.path.join(OUTBOX, f"{int(time.time())}_{safe}.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"<!-- To: {to} | Subject: {subject} -->\n{html}")
        return path

    user = os.getenv("SMTP_USER", "")
    sender = os.getenv("SMTP_FROM") or user
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"Botany Buddy <{sender}>"
    msg["To"] = to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")

    port = int(os.getenv("SMTP_PORT", "587"))
    with smtplib.SMTP(host, port, timeout=20) as server:
        if os.getenv("SMTP_TLS", "1") != "0":
            server.starttls()
        if user:
            server.login(user, os.getenv("SMTP_PASSWORD", ""))
        server.send_message(msg)
    return "smtp"
