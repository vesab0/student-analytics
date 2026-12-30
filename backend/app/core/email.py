import asyncio
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import settings

SMTP_HOST = "smtp-relay.brevo.com"
SMTP_PORT = 587


class EmailError(Exception):
    pass


def _send(message: EmailMessage) -> None:
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(settings.brevo_smtp_login, settings.brevo_api_key)
        smtp.send_message(message)


async def send_email(to: str, subject: str, text: str, html: str) -> None:
    message = EmailMessage()
    message["From"] = formataddr(("Class Check-in", settings.email_from))
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    try:
        await asyncio.to_thread(_send, message)
    except OSError as error:  # covers smtplib's errors too
        raise EmailError(f"Brevo did not take the email: {error}") from error
