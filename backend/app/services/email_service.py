import email.message
import logging
import smtplib
import time
from abc import ABC, abstractmethod
from typing import Optional

import httpx

from app.core.config import settings
from app.services.email_templates import build_responsive_email_html

logger = logging.getLogger("dayflow.email")


class EmailProvider(ABC):
    @abstractmethod
    def send_verification_email(self, to_email: str, display_name: str, verification_url: str) -> None:
        """Send account verification email."""
        pass

    @abstractmethod
    def send_password_reset_email(self, to_email: str, display_name: str, reset_url: str) -> None:
        """Send password reset email."""
        pass

    @abstractmethod
    def send_reminder_email(
        self,
        to_email: str,
        display_name: str,
        title: str,
        description: Optional[str] = None,
        task_title: Optional[str] = None,
        scheduled_at_str: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        """Send reminder notification email."""
        pass

    @abstractmethod
    def send_notification_email(
        self,
        to_email: str,
        display_name: str,
        subject: str,
        title: str,
        body_text: str,
        metadata_fields: Optional[dict] = None,
        cta_text: Optional[str] = None,
        cta_url: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        """Send generic notification email (goals, finance, automations) with HTML & plaintext."""
        pass


class DevelopmentEmailProvider(EmailProvider):
    """Console/Terminal development email simulator.
    
    Generates and prints verification, reset, and reminder links clearly to logs/stdout.
    """

    def send_verification_email(self, to_email: str, display_name: str, verification_url: str) -> None:
        logger.info(
            "\n"
            "======================= [DEV EMAIL SIMULATOR] =======================\n"
            "TO: %s <%s>\n"
            "FROM: %s <%s>\n"
            "SUBJECT: Verify your DayFlow account\n"
            "BODY:\n"
            "Hello %s,\n\n"
            "Welcome to DayFlow! Please verify your email by clicking the link below:\n"
            "%s\n\n"
            "(This link expires in %d hours)\n"
            "=====================================================================",
            display_name,
            to_email,
            settings.EMAIL_FROM_NAME,
            settings.EMAIL_FROM,
            display_name,
            verification_url,
            settings.VERIFICATION_TOKEN_EXPIRE_HOURS,
        )

    def send_password_reset_email(self, to_email: str, display_name: str, reset_url: str) -> None:
        logger.info(
            "\n"
            "======================= [DEV EMAIL SIMULATOR] =======================\n"
            "TO: %s <%s>\n"
            "FROM: %s <%s>\n"
            "SUBJECT: Reset your DayFlow password\n"
            "BODY:\n"
            "Hello %s,\n\n"
            "A password reset request was received for your DayFlow account.\n"
            "Click the link below to set a new password:\n"
            "%s\n\n"
            "(This link expires in %d minutes. If you did not request this, ignore this email.)\n"
            "=====================================================================",
            display_name,
            to_email,
            settings.EMAIL_FROM_NAME,
            settings.EMAIL_FROM,
            display_name,
            reset_url,
            settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
        )

    def send_reminder_email(
        self,
        to_email: str,
        display_name: str,
        title: str,
        description: Optional[str] = None,
        task_title: Optional[str] = None,
        scheduled_at_str: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        logger.info(
            "\n"
            "======================= [DEV EMAIL SIMULATOR] =======================\n"
            "TO: %s <%s>\n"
            "FROM: %s <%s>\n"
            "MESSAGE-ID: %s\n"
            "SUBJECT: DayFlow Reminder: %s\n"
            "BODY:\n"
            "Hello %s,\n\n"
            "This is a reminder for: %s\n"
            "Description: %s\n"
            "Associated Task: %s\n"
            "Scheduled Time: %s\n\n"
            "— The DayFlow Team\n"
            "=====================================================================",
            display_name,
            to_email,
            settings.EMAIL_FROM_NAME,
            settings.EMAIL_FROM,
            message_id or "(Generated)",
            title,
            display_name,
            title,
            description or "(None)",
            task_title or "(None)",
            scheduled_at_str or "Now",
        )


    def send_notification_email(
        self,
        to_email: str,
        display_name: str,
        subject: str,
        title: str,
        body_text: str,
        metadata_fields: Optional[dict] = None,
        cta_text: Optional[str] = None,
        cta_url: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        logger.info(
            "\n"
            "======================= [DEV EMAIL SIMULATOR] =======================\n"
            "TO: %s <%s>\n"
            "FROM: %s <%s>\n"
            "MESSAGE-ID: %s\n"
            "SUBJECT: %s\n"
            "TITLE: %s\n"
            "BODY:\n"
            "Hello %s,\n\n"
            "%s\n\n"
            "Metadata: %s\n"
            "Action URL: %s\n"
            "— The DayFlow Team\n"
            "=====================================================================",
            display_name,
            to_email,
            settings.EMAIL_FROM_NAME,
            settings.EMAIL_FROM,
            message_id or "(Generated)",
            subject,
            title,
            display_name,
            body_text,
            metadata_fields or {},
            cta_url or "(None)",
        )


class SMTPEmailProvider(EmailProvider):
    """Production SMTP Email Provider supporting STARTTLS, SSL, and multipart/alternative MIME."""

    def __init__(self) -> None:
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.username = settings.SMTP_USERNAME
        self.password = settings.SMTP_PASSWORD
        self.use_tls = settings.SMTP_USE_TLS
        self.use_ssl = settings.SMTP_USE_SSL
        self.from_email = settings.EMAIL_FROM
        self.from_name = settings.EMAIL_FROM_NAME

        if not self.host:
            raise ValueError("SMTP_HOST must be configured to use SMTPEmailProvider")
        if not self.from_email:
            raise ValueError("EMAIL_FROM must be configured to use SMTPEmailProvider")

    def _send_message(
        self,
        to_email: str,
        subject: str,
        plain_body: str,
        html_body: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        msg = email.message.EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{self.from_name} <{self.from_email}>"
        msg["To"] = to_email
        if message_id:
            msg["Message-ID"] = message_id

        # Plaintext content first
        msg.set_content(plain_body)

        # Multipart alternative for HTML rendering
        if html_body:
            msg.add_alternative(html_body, subtype="html")

        try:
            if self.use_ssl:
                with smtplib.SMTP_SSL(self.host, self.port, timeout=10) as server:
                    if self.username and self.password:
                        server.login(self.username, self.password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(self.host, self.port, timeout=10) as server:
                    if self.use_tls:
                        server.starttls()
                    if self.username and self.password:
                        server.login(self.username, self.password)
                    server.send_message(msg)
        except (smtplib.SMTPAuthenticationError, smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused) as perm_exc:
            err_str = str(perm_exc)
            if self.password and self.password in err_str:
                err_str = err_str.replace(self.password, "******")
            logger.error("Permanent SMTP error to %s: %s", to_email, err_str)
            raise RuntimeError(f"PERMANENT_SMTP_ERROR: {err_str}") from perm_exc
        except Exception as exc:
            err_str = str(exc)
            if self.password and self.password in err_str:
                err_str = err_str.replace(self.password, "******")
            logger.error("Transient SMTP transmission error to %s: %s", to_email, err_str)
            raise RuntimeError(f"TRANSIENT_SMTP_ERROR: {err_str}") from exc

    def send_verification_email(self, to_email: str, display_name: str, verification_url: str) -> None:
        subject = "Verify your DayFlow account"
        plain_body = (
            f"Hello {display_name},\n\n"
            f"Welcome to DayFlow! Please verify your email by clicking the link below:\n"
            f"{verification_url}\n\n"
            f"(This link expires in {settings.VERIFICATION_TOKEN_EXPIRE_HOURS} hours)\n\n"
            f"— The DayFlow Team"
        )
        html_body = build_responsive_email_html(
            title="Verify Your DayFlow Account",
            preheader="Complete your registration on DayFlow",
            greeting_name=display_name,
            body_paragraphs=[
                "Welcome to DayFlow! We are excited to have you on board.",
                f"Please verify your email address to activate your account. This link will expire in {settings.VERIFICATION_TOKEN_EXPIRE_HOURS} hours.",
            ],
            cta_button_text="Verify Email Address",
            cta_button_url=verification_url,
            footer_note="If you did not sign up for a DayFlow account, you can safely ignore this email.",
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body)

    def send_password_reset_email(self, to_email: str, display_name: str, reset_url: str) -> None:
        subject = "Reset your DayFlow password"
        plain_body = (
            f"Hello {display_name},\n\n"
            f"A password reset request was received for your DayFlow account.\n"
            f"Click the link below to set a new password:\n"
            f"{reset_url}\n\n"
            f"(This link expires in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes. If you did not request this, ignore this email.)\n\n"
            f"— The DayFlow Team"
        )
        html_body = build_responsive_email_html(
            title="Reset Your DayFlow Password",
            preheader="Password reset request for DayFlow",
            greeting_name=display_name,
            body_paragraphs=[
                "A password reset request was received for your DayFlow account.",
                f"Click the button below to set a new password. This link will expire in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes.",
            ],
            cta_button_text="Reset Password",
            cta_button_url=reset_url,
            footer_note="If you did not request a password reset, please secure your account immediately.",
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body)

    def send_reminder_email(
        self,
        to_email: str,
        display_name: str,
        title: str,
        description: Optional[str] = None,
        task_title: Optional[str] = None,
        scheduled_at_str: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        subject = f"DayFlow Reminder: {title}"
        plain_body = (
            f"Hello {display_name},\n\n"
            f"This is a reminder from DayFlow:\n\n"
            f"Title: {title}\n"
            f"Details: {description or 'N/A'}\n"
            f"Linked Task: {task_title or 'N/A'}\n"
            f"Scheduled At: {scheduled_at_str or 'Now'}\n\n"
            f"Log in to DayFlow to view or manage your tasks and reminders.\n\n"
            f"— The DayFlow Team"
        )
        meta = {
            "Reminder Title": title,
            "Scheduled At": scheduled_at_str or "Now",
        }
        if task_title:
            meta["Linked Task"] = task_title
        if description:
            meta["Details"] = description

        html_body = build_responsive_email_html(
            title=f"Reminder: {title}",
            preheader=f"DayFlow notification: {title}",
            greeting_name=display_name,
            body_paragraphs=[
                "You have a scheduled reminder that is now due on DayFlow:",
            ],
            metadata_fields=meta,
            cta_button_text="Open DayFlow",
            cta_button_url="http://localhost:5173",
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body, message_id=message_id)

    def send_notification_email(
        self,
        to_email: str,
        display_name: str,
        subject: str,
        title: str,
        body_text: str,
        metadata_fields: Optional[dict] = None,
        cta_text: Optional[str] = None,
        cta_url: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        plain_body = (
            f"Hello {display_name},\n\n"
            f"{title}\n\n"
            f"{body_text}\n\n"
            f"— The DayFlow Team"
        )
        html_body = build_responsive_email_html(
            title=title,
            preheader=subject,
            greeting_name=display_name,
            body_paragraphs=[body_text],
            metadata_fields=metadata_fields,
            cta_button_text=cta_text or "Open DayFlow",
            cta_button_url=cta_url or "http://localhost:5173",
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body, message_id=message_id)



class ResendEmailProvider(EmailProvider):
    """HTTPS REST API email provider using Resend (compatible with Render Free)."""

    def __init__(self) -> None:
        if not settings.RESEND_API_KEY:
            raise ValueError("RESEND_API_KEY must be configured to use ResendEmailProvider")

    def _send_message(
        self,
        to_email: str,
        subject: str,
        plain_body: str,
        html_body: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        payload: dict = {
            "from": f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>",
            "to": [to_email],
            "subject": subject,
            "text": plain_body,
        }
        if html_body:
            payload["html"] = html_body
        if message_id:
            payload["headers"] = {"Message-ID": message_id}

        headers = {
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Content-Type": "application/json",
        }
        try:
            response = httpx.post(
                settings.RESEND_API_URL,
                json=payload,
                headers=headers,
                timeout=settings.EMAIL_HTTP_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            logger.error("HTTPS email delivery timed out for recipient %s", to_email)
            raise RuntimeError("HTTPS email delivery timed out") from exc
        except httpx.HTTPStatusError as exc:
            logger.error(
                "HTTPS email delivery failed with status %s for recipient %s",
                exc.response.status_code,
                to_email,
            )
            raise RuntimeError(f"HTTPS email delivery failed with HTTP {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            logger.error("HTTPS email delivery transport error for recipient %s", to_email)
            raise RuntimeError("HTTPS email delivery transport error") from exc

    def send_verification_email(self, to_email: str, display_name: str, verification_url: str) -> None:
        subject = "Verify your DayFlow account"
        plain_body = (
            f"Hello {display_name},\n\n"
            f"Welcome to DayFlow! Please verify your email by clicking the link below:\n"
            f"{verification_url}\n\n"
            f"This link expires in {settings.VERIFICATION_TOKEN_EXPIRE_HOURS} hours.\n\n"
            f"— The DayFlow Team"
        )
        html_body = build_responsive_email_html(
            title="Verify your DayFlow account",
            preheader="Confirm your email address to get started with DayFlow.",
            greeting_name=display_name,
            body_paragraphs=[
                "Welcome to DayFlow! Please verify your email address to activate your account.",
                f"This verification link will expire in {settings.VERIFICATION_TOKEN_EXPIRE_HOURS} hours.",
            ],
            cta_button_text="Verify Email Address",
            cta_button_url=verification_url,
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body)

    def send_password_reset_email(self, to_email: str, display_name: str, reset_url: str) -> None:
        subject = "Reset your DayFlow password"
        plain_body = (
            f"Hello {display_name},\n\n"
            f"A password reset request was received for your DayFlow account.\n"
            f"Click the link below to set a new password:\n"
            f"{reset_url}\n\n"
            f"This link expires in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes. "
            f"If you did not request this, you can safely ignore this email.\n\n"
            f"— The DayFlow Team"
        )
        html_body = build_responsive_email_html(
            title="Reset your password",
            preheader="Action required: Reset your DayFlow account password.",
            greeting_name=display_name,
            body_paragraphs=[
                "We received a request to reset the password for your DayFlow account.",
                f"This reset link is valid for {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes. "
                "If you did not request a password reset, you can safely ignore this email.",
            ],
            cta_button_text="Reset Password",
            cta_button_url=reset_url,
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body)

    def send_reminder_email(
        self,
        to_email: str,
        display_name: str,
        title: str,
        description: Optional[str] = None,
        task_title: Optional[str] = None,
        scheduled_at_str: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        subject = f"Reminder: {title}"
        lines = [
            f"Hello {display_name},",
            "",
            "You have a scheduled reminder on DayFlow:",
            f"Title: {title}",
        ]
        if task_title:
            lines.append(f"Linked Task: {task_title}")
        if scheduled_at_str:
            lines.append(f"Scheduled For: {scheduled_at_str}")
        if description:
            lines.append(f"Details: {description}")
        lines.extend(["", "— The DayFlow Team"])
        plain_body = "\n".join(lines)

        meta = {
            "Reminder Title": title,
            "Scheduled At": scheduled_at_str or "Now",
        }
        if task_title:
            meta["Linked Task"] = task_title
        if description:
            meta["Details"] = description

        html_body = build_responsive_email_html(
            title=f"Reminder: {title}",
            preheader=f"DayFlow notification: {title}",
            greeting_name=display_name,
            body_paragraphs=["You have a scheduled reminder that is now due on DayFlow:"],
            metadata_fields=meta,
            cta_button_text="Open DayFlow",
            cta_button_url=settings.FRONTEND_URL,
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body, message_id=message_id)

    def send_notification_email(
        self,
        to_email: str,
        display_name: str,
        subject: str,
        title: str,
        body_text: str,
        metadata_fields: Optional[dict] = None,
        cta_text: Optional[str] = None,
        cta_url: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        plain_body = (
            f"Hello {display_name},\n\n"
            f"{title}\n\n"
            f"{body_text}\n\n"
            f"— The DayFlow Team"
        )
        html_body = build_responsive_email_html(
            title=title,
            preheader=subject,
            greeting_name=display_name,
            body_paragraphs=[body_text],
            metadata_fields=metadata_fields,
            cta_button_text=cta_text or "Open DayFlow",
            cta_button_url=cta_url or settings.FRONTEND_URL,
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body, message_id=message_id)


class SendlibertyEmailProvider(EmailProvider):
    """HTTPS REST API email provider using Sendliberty (https://sendliberty.com/api/send)."""

    _MAX_RETRIES = 1

    def __init__(self) -> None:
        if not settings.SENDLIBERTY_API_KEY or not settings.SENDLIBERTY_API_KEY.strip():
            raise ValueError("SENDLIBERTY_API_KEY must be configured to use SendlibertyEmailProvider")
        if not settings.EMAIL_FROM or not settings.EMAIL_FROM.strip():
            raise ValueError("EMAIL_FROM must be configured to use SendlibertyEmailProvider")

    def _send_message(
        self,
        to_email: str,
        subject: str,
        plain_body: str,
        html_body: Optional[str] = None,
    ) -> None:
        payload: dict = {
            "from": f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>",
            "to": to_email,
            "subject": subject,
            "text": plain_body,
        }
        if html_body:
            payload["html"] = html_body

        headers = {
            "Authorization": f"Bearer {settings.SENDLIBERTY_API_KEY}",
            "Content-Type": "application/json",
        }

        last_exc: Optional[Exception] = None
        for attempt in range(self._MAX_RETRIES + 1):
            try:
                response = httpx.post(
                    settings.SENDLIBERTY_API_URL,
                    json=payload,
                    headers=headers,
                    timeout=settings.EMAIL_HTTP_TIMEOUT_SECONDS,
                )
                response.raise_for_status()
                return
            except httpx.TimeoutException as exc:
                last_exc = exc
                logger.warning("Sendliberty email delivery timed out (attempt %d)", attempt + 1)
                if attempt < self._MAX_RETRIES:
                    continue
                raise RuntimeError("Sendliberty email delivery timed out") from exc
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                if status_code in (401, 403):
                    logger.error("Sendliberty authentication/authorization failed with HTTP %d", status_code)
                    raise RuntimeError(f"Sendliberty email delivery unauthorized (HTTP {status_code})") from exc
                if status_code == 429:
                    retry_after_raw = exc.response.headers.get("Retry-After", "1")
                    try:
                        delay = min(max(float(retry_after_raw), 0.0), 2.0)
                    except ValueError:
                        delay = 1.0
                    logger.warning("Sendliberty rate limited (HTTP 429); attempt %d", attempt + 1)
                    if attempt < self._MAX_RETRIES:
                        time.sleep(delay)
                        continue
                    raise RuntimeError("Sendliberty email delivery rate limited (HTTP 429)") from exc
                if status_code >= 500:
                    logger.warning("Sendliberty server error HTTP %d (attempt %d)", status_code, attempt + 1)
                    if attempt < self._MAX_RETRIES:
                        continue
                    raise RuntimeError(f"Sendliberty email delivery failed with HTTP {status_code}") from exc
                logger.error("Sendliberty email delivery failed with HTTP %d", status_code)
                raise RuntimeError(f"Sendliberty email delivery failed with HTTP {status_code}") from exc
            except httpx.HTTPError as exc:
                logger.error("Sendliberty email delivery transport error")
                raise RuntimeError("Sendliberty email delivery transport error") from exc

        if last_exc is not None:
            raise RuntimeError("Sendliberty email delivery failed") from last_exc

    def send_verification_email(self, to_email: str, display_name: str, verification_url: str) -> None:
        subject = "Verify your DayFlow account"
        plain_body = (
            f"Hello {display_name},\n\n"
            f"Welcome to DayFlow! Please verify your email by clicking the link below:\n"
            f"{verification_url}\n\n"
            f"This link expires in {settings.VERIFICATION_TOKEN_EXPIRE_HOURS} hours.\n\n"
            f"— The DayFlow Team"
        )
        html_body = build_responsive_email_html(
            title="Verify your DayFlow account",
            preheader="Confirm your email address to get started with DayFlow.",
            greeting_name=display_name,
            body_paragraphs=[
                "Welcome to DayFlow! Please verify your email address to activate your account.",
                f"This verification link will expire in {settings.VERIFICATION_TOKEN_EXPIRE_HOURS} hours.",
            ],
            cta_button_text="Verify Email Address",
            cta_button_url=verification_url,
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body)

    def send_password_reset_email(self, to_email: str, display_name: str, reset_url: str) -> None:
        subject = "Reset your DayFlow password"
        plain_body = (
            f"Hello {display_name},\n\n"
            f"A password reset request was received for your DayFlow account.\n"
            f"Click the link below to set a new password:\n"
            f"{reset_url}\n\n"
            f"This link expires in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes. "
            f"If you did not request this, you can safely ignore this email.\n\n"
            f"— The DayFlow Team"
        )
        html_body = build_responsive_email_html(
            title="Reset your password",
            preheader="Action required: Reset your DayFlow account password.",
            greeting_name=display_name,
            body_paragraphs=[
                "We received a request to reset the password for your DayFlow account.",
                f"This reset link is valid for {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes. "
                "If you did not request a password reset, you can safely ignore this email.",
            ],
            cta_button_text="Reset Password",
            cta_button_url=reset_url,
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body)

    def send_reminder_email(
        self,
        to_email: str,
        display_name: str,
        title: str,
        description: Optional[str] = None,
        task_title: Optional[str] = None,
        scheduled_at_str: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        subject = f"Reminder: {title}"
        lines = [
            f"Hello {display_name},",
            "",
            "You have a scheduled reminder on DayFlow:",
            f"Title: {title}",
        ]
        if task_title:
            lines.append(f"Linked Task: {task_title}")
        if scheduled_at_str:
            lines.append(f"Scheduled For: {scheduled_at_str}")
        if description:
            lines.append(f"Details: {description}")
        lines.extend(["", "— The DayFlow Team"])
        plain_body = "\n".join(lines)

        meta = {
            "Reminder Title": title,
            "Scheduled At": scheduled_at_str or "Now",
        }
        if task_title:
            meta["Linked Task"] = task_title
        if description:
            meta["Details"] = description

        html_body = build_responsive_email_html(
            title=f"Reminder: {title}",
            preheader=f"DayFlow notification: {title}",
            greeting_name=display_name,
            body_paragraphs=["You have a scheduled reminder that is now due on DayFlow:"],
            metadata_fields=meta,
            cta_button_text="Open DayFlow",
            cta_button_url=settings.FRONTEND_URL,
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body)

    def send_notification_email(
        self,
        to_email: str,
        display_name: str,
        subject: str,
        title: str,
        body_text: str,
        metadata_fields: Optional[dict] = None,
        cta_text: Optional[str] = None,
        cta_url: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> None:
        plain_body = (
            f"Hello {display_name},\n\n"
            f"{title}\n\n"
            f"{body_text}\n\n"
            f"— The DayFlow Team"
        )
        html_body = build_responsive_email_html(
            title=title,
            preheader=subject,
            greeting_name=display_name,
            body_paragraphs=[body_text],
            metadata_fields=metadata_fields,
            cta_button_text=cta_text or "Open DayFlow",
            cta_button_url=cta_url or settings.FRONTEND_URL,
        )
        self._send_message(to_email, subject, plain_body, html_body=html_body)


def get_email_provider() -> EmailProvider:
    """Factory creating configured email provider."""
    if settings.EMAIL_PROVIDER == "smtp":
        return SMTPEmailProvider()
    if settings.EMAIL_PROVIDER == "resend":
        return ResendEmailProvider()
    if settings.EMAIL_PROVIDER == "sendliberty":
        return SendlibertyEmailProvider()
    return DevelopmentEmailProvider()
