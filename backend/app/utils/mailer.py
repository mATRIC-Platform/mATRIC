import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from ..config import settings

logger = logging.getLogger(__name__)


def send_email(to_email: str, subject: str, html_content: str) -> bool:
    """Send an HTML email using the SMTP settings from configuration.

    Returns True when the message was handed to the SMTP server. When no
    SMTP host is configured, the message is logged instead of sent and the
    function returns False, so development environments never need a real
    mail server and misconfiguration cannot raise inside request handlers.
    """
    if not settings.smtp_host:
        logger.warning(
            "SMTP host not configured; email to %s with subject %r was not sent",
            to_email,
            subject,
        )
        return False

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = f"{settings.emails_from_name} <{settings.emails_from_email}>"
    message["To"] = to_email
    message.attach(MIMEText(html_content, "html"))

    try:
        server: smtplib.SMTP
        if settings.smtp_ssl:
            server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port)
        with server:
            if settings.smtp_tls and not settings.smtp_ssl:
                server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.emails_from_email, [to_email], message.as_string())
        logger.info("Email sent to %s with subject %r", to_email, subject)
        return True
    except Exception:
        logger.exception("Failed to send email to %s", to_email)
        return False


def send_reset_password_email(to_email: str, token: str) -> bool:
    """Send the password reset email containing the reset link."""
    reset_link = f"{settings.server_host}/reset-password?token={token}"
    subject = "mATRIC password reset"
    html_content = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #334155;">
        <h2 style="color: #0B1F3A;">Password reset</h2>
        <p>A password reset was requested for this email address on the
        mATRIC platform.</p>
        <p>The link below is valid for 30 minutes and can be used once:</p>
        <p><a href="{reset_link}"
              style="background: #0B1F3A; color: #FFFFFF; padding: 10px 18px;
                     text-decoration: none; border-radius: 6px;">
              Reset password</a></p>
        <p>If the button does not work, this address can be opened
        directly:<br>{reset_link}</p>
        <p>If this request was not made by the account holder, no action is
        needed and the password remains unchanged.</p>
      </body>
    </html>
    """
    return send_email(to_email, subject, html_content)
