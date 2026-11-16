from __future__ import annotations

import hashlib
import hmac
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, ClassVar

PBKDF2_ITERATIONS = 200_000
SALT_SIZE_BYTES = 16
SESSION_TIMEOUT_SEC = 900

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z][A-Za-z0-9_]{2,63}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User:
    def __init__(
        self,
        username: str,
        email: str,
        password: str,
        role: str = "user",
        active: bool = True,
    ) -> None:
        if not username or not username.strip():
            raise ValueError("Ім'я користувача не може бути порожнім")
        self.username = username
        self.role = role
        self.active = active
        self.__password_hash: bytes = b""
        self.__password_salt: bytes = b""
        self.email = email
        self.set_password(password)

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        if not isinstance(value, str) or not EMAIL_PATTERN.fullmatch(value):
            raise ValueError(f"Некоректний email: {value!r}")
        self._email = value

    @staticmethod
    def _hash(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
        )

    def set_password(self, password: str) -> None:
        if not isinstance(password, str) or not password:
            raise ValueError("Пароль не може бути порожнім")
        self.__password_salt = os.urandom(SALT_SIZE_BYTES)
        self.__password_hash = self._hash(password, self.__password_salt)

    def check_password(self, password: str) -> bool:
        if not isinstance(password, str):
            return False
        candidate = self._hash(password, self.__password_salt)
        return hmac.compare_digest(candidate, self.__password_hash)

    def deactivate(self) -> None:
        self.active = False

    def __str__(self) -> str:
        status = "active" if self.active else "inactive"
        return f"User({self.username}, {self.email}, role={self.role}, {status})"


class Admin(User):
    def __init__(
        self,
        username: str,
        email: str,
        password: str,
        permissions: Iterable[str] | None = None,
        active: bool = True,
    ) -> None:
        super().__init__(username, email, password, role="admin", active=active)
        self.permissions: set[str] = set(permissions) if permissions else set()

    def grant_permission(self, permission: str) -> None:
        self.permissions.add(permission)

    def revoke_permission(self, permission: str) -> None:
        self.permissions.discard(permission)

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def __str__(self) -> str:
        perms = ", ".join(sorted(self.permissions)) or "—"
        return f"{super().__str__()} permissions=[{perms}]"


class Session:
    def __init__(self, ip: str, login_time: datetime | None = None) -> None:
        self.ip = ip
        self.login_time = login_time or utc_now()
        self.last_activity = self.login_time

    def touch(self) -> None:
        self.last_activity = utc_now()

    def is_active(self, timeout_sec: int) -> bool:
        if timeout_sec <= 0:
            raise ValueError("timeout_sec має бути додатним")
        return utc_now() - self.last_activity < timedelta(seconds=timeout_sec)

    def __repr__(self) -> str:
        return f"Session(ip={self.ip!r}, login={self.login_time.isoformat()}, last={self.last_activity.isoformat()})"


@dataclass(frozen=True)
class AuditRecord:
    username: str
    action: str
    timestamp: datetime = field(default_factory=utc_now)

    def __str__(self) -> str:
        ts = self.timestamp.strftime("%Y-%m-%d %H:%M:%S %Z")
        return f"[{ts}] {self.username}: {self.action}"


class AuditLog:
    def __init__(self) -> None:
        self._records: list[AuditRecord] = []

    def add_log(self, username: str, action: str) -> AuditRecord:
        record = AuditRecord(username=username, action=action)
        self._records.append(record)
        return record

    @property
    def records(self) -> list[AuditRecord]:
        return list(self._records)

    def show_all(self) -> None:
        for record in self._records:
            print(f"  {record}")

    def __len__(self) -> int:
        return len(self._records)


class UserAccount:
    _ALLOWED_KEYS: ClassVar[dict[str, Any]] = {
        "user": User,
        "session": (Session, type(None)),
        "audit": AuditLog,
        "timeout": int,
    }

    def __init__(
        self,
        user: User,
        audit: AuditLog | None = None,
        timeout: int = SESSION_TIMEOUT_SEC,
    ) -> None:
        self.user = user
        self.audit = audit if audit is not None else AuditLog()
        self.session: Session | None = None
        self.timeout = timeout

    def login(self, username: str, password: str, ip: str) -> bool:
        if username != self.user.username or not self.user.active:
            self.audit.add_log(username, "login_failure")
            return False
        if not self.user.check_password(password):
            self.audit.add_log(username, "login_failure")
            return False
        self.session = Session(ip)
        self.session.touch()
        self.audit.add_log(username, f"login_success ip={ip}")
        return True

    def is_authenticated(self) -> bool:
        if self.session is None:
            return False
        if self.session.is_active(self.timeout):
            return True
        self.audit.add_log(self.user.username, "session_timeout")
        self.session = None
        return False

    def logout(self) -> None:
        if self.session is not None:
            self.session = None
            self.audit.add_log(self.user.username, "logout")

    def __getitem__(self, key: str) -> Any:
        if key not in self._ALLOWED_KEYS:
            raise KeyError(key)
        return getattr(self, key)

    def __setitem__(self, key: str, value: Any) -> None:
        if key not in self._ALLOWED_KEYS:
            raise KeyError(key)
        expected = self._ALLOWED_KEYS[key]
        if isinstance(value, bool) or not isinstance(value, expected):
            raise TypeError(f"Неправильний тип для {key!r}: {type(value).__name__}")
        setattr(self, key, value)


def run_demo() -> None:
    print("1. Створення користувачів")
    alice = User("alice", "alice_dev@example.com", "S3cur3-Pass!")
    root = Admin("root", "root_admin@corp.example.ua", "Root#Access9", ["read"])
    print(alice)
    print(root)
    print("\n 2. Успішний і невдалий вхід ")
    account = UserAccount(alice)
    print("Невірний пароль ->", account.login("alice", "qwerty", "10.0.0.5"))
    print("Вірний пароль   ->", account.login("alice", "S3cur3-Pass!", "10.0.0.5"))
    print("Автентифіковано ->", account.is_authenticated())
    print("Сеанс           ->", account["session"])
    print("\n 3. Зміна email із валідацією ")
    alice.email = "alice_new@example.org"
    print("Новий email:", alice.email)
    for bad in ("1alice@example.com", "al@example.com", "alice@localhost"):
        try:
            alice.email = bad
        except ValueError as exc:
            print("ValueError:", exc)
    print("\n 4. Права адміністратора")
    root.grant_permission("write")
    root.grant_permission("manage_users")
    print("has write?", root.has_permission("write"))
    root.revoke_permission("write")
    print("has write після revoke?", root.has_permission("write"))
    print(root)
    print("\n 5. __getitem__ / __setitem__ ")
    print("account['user'] ->", account["user"])
    for key, value in (("password_hash", b""), ("timeout", "900")):
        try:
            account[key] = value
        except (KeyError, TypeError) as exc:
            print(f"{type(exc).__name__}: {exc}")
    print("\n6. Завершення сеансу за таймаутом ")
    account.session.last_activity -= timedelta(seconds=SESSION_TIMEOUT_SEC + 1)
    print("Автентифіковано після 901 с бездіяльності ->", account.is_authenticated())
    print("\n 7. Повторний вхід і вихід ")
    account.login("alice", "S3cur3-Pass!", "10.0.0.7")
    account.logout()
    print("Автентифіковано після logout ->", account.is_authenticated())
    print("\n 8. Деактивований користувач ")
    alice.deactivate()
    print("Вхід деактивованого ->", account.login("alice", "S3cur3-Pass!", "10.0.0.7"))
    print("\n 9. Журнал аудиту")
    account.audit.show_all()


if __name__ == "__main__":
    run_demo()
