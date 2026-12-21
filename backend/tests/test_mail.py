"""Выбор режима SMTP и понятные ошибки при отправке писем."""

import logging
import smtplib
from typing import Any, ClassVar

import pytest

from app.core import mail
from app.core.config import Settings


class FakeSMTP:
    instances: ClassVar[list["FakeSMTP"]] = []
    fail_login: ClassVar[BaseException | None] = None

    def __init__(self, host: str, port: int, **kwargs: Any) -> None:
        self.host, self.port, self.kwargs = host, port, kwargs
        self.calls: list[str] = []
        FakeSMTP.instances.append(self)

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *_: object) -> None:
        self.calls.append("quit")

    def starttls(self, **_: Any) -> None:
        self.calls.append("starttls")

    def login(self, user: str, password: str) -> None:
        if FakeSMTP.fail_login:
            raise FakeSMTP.fail_login
        self.calls.append(f"login:{user}")

    def send_message(self, msg: Any) -> None:
        self.calls.append(f"send:{msg['To']}")


class FakeSMTPSSL(FakeSMTP):
    pass


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSMTP]:
    FakeSMTP.instances = []
    FakeSMTP.fail_login = None
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", FakeSMTPSSL)
    return FakeSMTP


def _settings(monkeypatch: pytest.MonkeyPatch, **values: Any) -> None:
    base = {
        "smtp_host": "smtp.yandex.ru",
        "smtp_user": "navigator@yandex.ru",
        "smtp_password": "app-password",
        "smtp_from": "navigator@yandex.ru",
    }
    settings = Settings(**(base | values))
    monkeypatch.setattr(mail, "get_settings", lambda: settings)


def test_port_465_uses_ssl(monkeypatch: pytest.MonkeyPatch, smtp: type[FakeSMTP]) -> None:
    _settings(monkeypatch, smtp_port=465)
    assert mail.send_mail("a@b.ru", "Код входа: 1", "текст") is True
    conn = smtp.instances[0]
    assert isinstance(conn, FakeSMTPSSL)
    assert conn.calls == ["login:navigator@yandex.ru", "send:a@b.ru", "quit"]


def test_port_587_uses_starttls(monkeypatch: pytest.MonkeyPatch, smtp: type[FakeSMTP]) -> None:
    _settings(monkeypatch, smtp_port=587)
    assert mail.send_mail("a@b.ru", "Тема", "текст") is True
    conn = smtp.instances[0]
    assert not isinstance(conn, FakeSMTPSSL)
    assert conn.calls[0] == "starttls"


def test_explicit_ssl_setting_wins(monkeypatch: pytest.MonkeyPatch, smtp: type[FakeSMTP]) -> None:
    _settings(monkeypatch, smtp_port=2525, smtp_ssl=True)
    mail.send_mail("a@b.ru", "Тема", "текст")
    assert isinstance(smtp.instances[0], FakeSMTPSSL)


def test_auth_error_is_explained_and_code_logged_in_dev(
    monkeypatch: pytest.MonkeyPatch, smtp: type[FakeSMTP], caplog: pytest.LogCaptureFixture
) -> None:
    _settings(monkeypatch, smtp_port=465)
    smtp.fail_login = smtplib.SMTPAuthenticationError(535, b"invalid user or password")
    with caplog.at_level(logging.WARNING, logger=mail.__name__):
        assert mail.send_mail("a@b.ru", "Код входа: 510547", "Код: 510547") is False
    assert "пароль приложения" in caplog.text
    assert "510547" in caplog.text


def test_production_does_not_log_body(
    monkeypatch: pytest.MonkeyPatch, smtp: type[FakeSMTP], caplog: pytest.LogCaptureFixture
) -> None:
    _settings(monkeypatch, smtp_port=465, environment="production", jwt_secret="x" * 40)
    smtp.fail_login = smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
    with caplog.at_level(logging.WARNING, logger=mail.__name__):
        assert mail.send_mail("a@b.ru", "Тема", "секретная ссылка") is False
    assert "SMTP_PORT=587" in caplog.text
    assert "секретная ссылка" not in caplog.text
