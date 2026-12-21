"""Отправка писем через SMTP оператора."""

import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import Settings, get_settings

log = logging.getLogger(__name__)

TIMEOUT = 15


def _use_ssl(settings: Settings) -> bool:
    """Порт 465 (Яндекс, Mail.ru, Gmail) ждёт TLS сразу, 587 и 25 — STARTTLS после приветствия."""
    if settings.smtp_ssl is not None:
        return settings.smtp_ssl
    return settings.smtp_port == 465


def _hint(exc: BaseException, settings: Settings) -> str:
    """Подсказка оператору по типичным ошибкам почтовых сервисов."""
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return (
            "сервер не принял логин или пароль. Для Яндекса нужен пароль приложения "
            "(id.yandex.ru → Безопасность → Пароли приложений → Почта) и включённый доступ "
            "почтовых программ (Почта → Настройки → Почтовые программы)"
        )
    if isinstance(exc, (smtplib.SMTPSenderRefused, smtplib.SMTPDataError)):
        return f"сервер отклонил отправителя: SMTP_FROM ({settings.smtp_from}) должен совпадать с SMTP_USER"
    if isinstance(exc, smtplib.SMTPServerDisconnected):
        mode = "SSL" if _use_ssl(settings) else "STARTTLS"
        other = "587" if settings.smtp_port == 465 else "465"
        return (
            f"сервер закрыл соединение (порт {settings.smtp_port}, режим {mode}). "
            f"Проверьте пару порт/режим или попробуйте SMTP_PORT={other}"
        )
    if isinstance(exc, ssl.SSLError):
        return (
            "ошибка TLS: возможно, на этом порту нет SSL — задайте SMTP_SSL=false или SMTP_PORT=587"
        )
    if isinstance(exc, (TimeoutError, ConnectionError, OSError)):
        return (
            f"нет соединения с {settings.smtp_host}:{settings.smtp_port}: "
            "проверьте адрес, порт и что сеть/провайдер не блокирует исходящий SMTP"
        )
    return "неизвестная ошибка SMTP"


def _connect(settings: Settings) -> smtplib.SMTP:
    context = ssl.create_default_context()
    if _use_ssl(settings):
        return smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, timeout=TIMEOUT, context=context
        )
    smtp = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT)
    if settings.smtp_starttls:
        smtp.starttls(context=context)
    return smtp


def send_mail(to: str, subject: str, body: str) -> bool:
    """Отправляет письмо; True — сервер его принял. Ошибки пишутся в лог, наружу не бросаются."""
    settings = get_settings()
    if not settings.smtp_host:
        if settings.environment == "production":
            log.error("SMTP_HOST не задан: письмо «%s» не отправлено", subject)
        else:
            # В разработке письмо видно в логе API, чтобы пройти сценарий без почтового сервера.
            log.warning("Письмо для %s: %s\n%s", to, subject, body)
        return False
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with _connect(settings) as smtp:
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:
        log.error(
            "Не удалось отправить письмо «%s» через %s:%s: %s — %s",
            subject,
            settings.smtp_host,
            settings.smtp_port,
            _hint(exc, settings),
            exc,
        )
        if settings.environment != "production":
            # Чтобы в разработке можно было войти, пока почта не настроена.
            log.warning("Письмо для %s (не доставлено): %s\n%s", to, subject, body)
        return False
    log.info("Письмо «%s» отправлено на %s", subject, to)
    return True


if __name__ == "__main__":
    # Проверка настроек почты: python -m app.core.mail адрес@пример.ру
    import sys

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if len(sys.argv) != 2:
        sys.exit("Использование: python -m app.core.mail адрес@пример.ру")
    ok = send_mail(
        sys.argv[1], "Проверка почты Профнавигатора", "Если вы видите это письмо, SMTP настроен."
    )
    sys.exit(0 if ok else 1)
