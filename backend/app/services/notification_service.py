"""Email notifications for confirmed job application submissions."""
import asyncio
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings
from app.models.job import Application
from app.models.user import User


def _send_submission_email(recipient: str, title: str, company: str) -> None:
    settings = get_settings()
    message = EmailMessage()
    message["Subject"] = f"Application submitted: {title}"
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = recipient
    message.set_content(
        f"Your application was successfully submitted.\n\n"
        f"Position: {title}\nCompany: {company or 'Not specified'}\n\n"
        "You can review its status in the Applied Jobs section of AI Job Search."
    )
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls()
        if settings.SMTP_USERNAME:
            smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        smtp.send_message(message)


def smtp_is_configured() -> bool:
    """Return whether the minimum safe SMTP settings are present and coherent."""
    settings = get_settings()
    return bool(
        settings.SMTP_HOST.strip()
        and settings.SMTP_FROM_EMAIL.strip()
        and 1 <= settings.SMTP_PORT <= 65535
        and (bool(settings.SMTP_USERNAME) == bool(settings.SMTP_PASSWORD))
    )


def _send_password_reset_email(recipient: str, reset_url: str) -> None:
    settings = get_settings()
    message = EmailMessage()
    message["Subject"] = "Reset your AI Job Search password"
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = recipient
    message.set_content(
        "We received a request to reset the password for your AI Job Search account.\n\n"
        f"Use this one-time link within 30 minutes:\n{reset_url}\n\n"
        "If you did not request this, you can ignore this email. Your password will not change."
    )
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls()
        if settings.SMTP_USERNAME:
            smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        smtp.send_message(message)


async def send_password_reset_email(recipient: str, reset_url: str) -> None:
    """Send a reset link without logging its recipient or token-bearing URL."""
    if not smtp_is_configured():
        raise RuntimeError("Password reset email is not configured")
    await asyncio.to_thread(_send_password_reset_email, recipient, reset_url)


async def notify_application_submitted(user: User, application: Application) -> bool:
    """Send a notification if SMTP is configured; return whether it was sent."""
    settings = get_settings()
    if not (settings.SMTP_HOST and settings.SMTP_FROM_EMAIL and user.email):
        return False
    job = application.job
    try:
        await asyncio.to_thread(
            _send_submission_email,
            user.email,
            job.title if job else "Job application",
            job.company if job else "",
        )
        return True
    except Exception:
        # Submission has already succeeded; a mail outage must not undo it.
        return False
