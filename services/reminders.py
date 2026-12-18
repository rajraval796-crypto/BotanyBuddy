"""
reminders.py - the daily "your plants need you" email.

A scheduler (APScheduler, started in app.py) calls send_due_reminders() every
morning. You can also trigger it by hand while demoing (see the Settings page).
"""
import html
import logging
import os
from datetime import date

import db
import mailer
import service

log = logging.getLogger("botany.reminders")


def build_email(first_name: str, state: dict, site_url: str):
    """Returns (subject, html, text) for one user."""
    tasks = state["tasks"]
    skipped = state["skipped"]
    n = len(tasks)
    name = html.escape(first_name or "plant lover")

    if n:
        subject = f"🌱 {n} plant task{'s' if n != 1 else ''} for today"
        items_html = "".join(
            f"<li style='margin:6px 0;{'color:#c62828;' if t['overdue'] else ''}'>{html.escape(t['text'])}"
            f"{' <em>(overdue)</em>' if t['overdue'] else ''}</li>" for t in tasks)
        items_txt = "\n".join(f"  - {t['text']}{' (overdue)' if t['overdue'] else ''}" for t in tasks)
        intro_html = "Your plants need a little love today:"
        intro_txt = "Your plants need a little love today:"
    else:
        subject = "🌿 All your plants are happy today"
        items_html = "<li>Nothing to do today - enjoy your garden!</li>"
        items_txt = "  Nothing to do today - enjoy your garden!"
        intro_html = intro_txt = "Good news:"

    skip_html = skip_txt = ""
    if skipped:
        skip_html = "<p style='color:#555'>☔ Skipped because of rain:<br>" + "<br>".join(
            html.escape(s["text"]) for s in skipped) + "</p>"
        skip_txt = "\nSkipped because of rain:\n" + "\n".join(f"  - {s['text']}" for s in skipped)

    page = f"""<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;border:1px solid #e0e0e0;border-radius:12px;overflow:hidden">
  <div style="background:#2e7d32;color:#fff;padding:18px 22px;font-size:20px">🌱 Botany Buddy</div>
  <div style="padding:20px 22px">
    <p>Hi {name},</p><p>{intro_html}</p>
    <ul style="padding-left:20px">{items_html}</ul>{skip_html}
    <p><a href="{html.escape(site_url)}" style="background:#2e7d32;color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none">Open my dashboard</a></p>
  </div></div>"""
    text = f"Hi {first_name or 'plant lover'},\n\n{intro_txt}\n{items_txt}\n{skip_txt}\n\nOpen your dashboard: {site_url}\n"
    return subject, page, text


def send_for_user(user: dict, today: date = None, only_if_tasks: bool = True) -> dict:
    """Send one user's reminder. Returns {sent: bool, where: ..., tasks: n}."""
    today = today or date.today()
    state = service.load_state(user["id"], today)
    if only_if_tasks and not state["tasks"]:
        return {"sent": False, "tasks": 0, "reason": "no tasks today"}
    site = os.getenv("SITE_URL", "http://localhost/BotanyBuddy_Test/dashboard")
    subject, page, text = build_email(user.get("first_name"), state, site)
    where = mailer.send_email(user["email"], subject, page, text)
    return {"sent": True, "tasks": len(state["tasks"]), "where": where}


def send_due_reminders(today: date = None) -> dict:
    """Send today's reminder to every opted-in user who has not had one yet today."""
    today = today or date.today()
    sent = skipped = failed = 0
    for u in db.get_users_with_reminders():
        if u.get("last_reminder_date") == today:
            skipped += 1
            continue
        try:
            result = send_for_user(u, today, only_if_tasks=True)
            if result["sent"]:
                sent += 1
            else:
                skipped += 1
            db.mark_reminded(u["id"], today)
        except Exception:
            log.exception("reminder for user %s failed", u.get("id"))
            failed += 1
    log.info("reminders: sent=%s skipped=%s failed=%s", sent, skipped, failed)
    return {"sent": sent, "skipped": skipped, "failed": failed}
