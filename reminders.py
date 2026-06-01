from apscheduler.schedulers.background import BackgroundScheduler
from dateparser.search import search_dates
from datetime import datetime

scheduler = BackgroundScheduler()
scheduler.start()

# Global reference to app instance (set at startup)
_app_instance = None

def set_app_instance(app):
    """Called from main app to enable GUI notifications for reminders"""
    global _app_instance
    _app_instance = app

def remind_user(task):
    if _app_instance and hasattr(_app_instance, 'show_notification'):
        _app_instance.after(0, lambda: _app_instance.show_notification(f"🔔 REMINDER: {task}", "info"))
    else:
        print(f"\n🔔 REMINDER: {task}\n")

def add_reminder(text):
    now = datetime.now()

    results = search_dates(
        text,
        settings={
            "PREFER_DATES_FROM": "future",
            "RELATIVE_BASE": now
        }
    )

    if not results:
        return "❌ Could not understand the date. Try: 'in 1 minute', 'tomorrow at 9 am'."

    date_text, parsed_date = results[0]

    task = (
        text.lower()
        .replace("remind me", "")
        .replace(date_text.lower(), "")
        .strip()
    )

    scheduler.add_job(
        remind_user,
        trigger="date",
        run_date=parsed_date,
        args=[task]
    )

    return f"✅ Reminder set for {parsed_date.strftime('%d %B %Y, %I:%M %p')}"
