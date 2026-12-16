import hashlib
import secrets
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from sqlalchemy import delete, insert, select

from .db import now
from .errors import DomainError, conflict
from .models import accounts, sessions

_hasher = PasswordHasher()
_dummy = _hasher.hash(secrets.token_hex(24))
ISSUER = "shipscale"
REFRESH_AGE = 14 * 86400


def hash_password(password):
    return _hasher.hash(password)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def unauthorized():
    return DomainError(401, "unauthorized", "Sign in to continue.")


def account_view(row):
    return {key: row[key] for key in ("id", "name", "email", "role")}


def add_account(conn, email, name, password, role="customer"):
    from sqlalchemy.exc import IntegrityError

    try:
        with conn.begin_nested():
            return (
                conn.execute(
                    insert(accounts)
                    .values(email=email.lower(), name=name, password=hash_password(password), role=role)
                    .returning(accounts)
                )
                .mappings()
                .one()
            )
    except IntegrityError as error:
        raise conflict("That email is already registered.") from error


class AuthService:
    def __init__(self, secret):
        self.secret = secret

    def login(self, conn, email, password):
        row = conn.execute(select(accounts).where(accounts.c.email == email.lower())).mappings().first()
        try:
            _hasher.verify(row["password"] if row else _dummy, password)
        except VerificationError as error:
            raise DomainError(401, "bad_credentials", "Email or password is incorrect.") from error
        if not row or not row["active"]:
            raise DomainError(401, "bad_credentials", "Email or password is incorrect.")
        return row

    def issue(self, conn, row):
        token = secrets.token_urlsafe(48)
        session_id = digest(token)
        conn.execute(
            delete(sessions).where(sessions.c.account_id == row["id"], sessions.c.expires_at <= now())
        )
        conn.execute(
            insert(sessions).values(
                id=session_id, account_id=row["id"], expires_at=now() + timedelta(seconds=REFRESH_AGE)
            )
        )
        access = jwt.encode(
            {
                "sub": row["id"],
                "sid": session_id,
                "iss": ISSUER,
                "aud": "shipscale-api",
                "exp": now() + timedelta(minutes=15),
            },
            self.secret,
            algorithm="HS256",
        )
        return {"access_token": access, "account": account_view(row)}, token

    def refresh(self, conn, token):
        account_id = conn.execute(
            delete(sessions)
            .where(sessions.c.id == digest(token), sessions.c.expires_at > now())
            .returning(sessions.c.account_id)
        ).scalar_one_or_none()
        if account_id is None:
            raise unauthorized()
        row = (
            conn.execute(select(accounts).where(accounts.c.id == account_id, accounts.c.active))
            .mappings()
            .first()
        )
        if row is None:
            raise unauthorized()
        return self.issue(conn, row)

    def read(self, conn, token):
        try:
            claims = jwt.decode(
                token,
                self.secret,
                algorithms=["HS256"],
                issuer=ISSUER,
                audience="shipscale-api",
                options={"require": ["exp", "sub", "sid"]},
            )
        except jwt.InvalidTokenError as error:
            raise unauthorized() from error
        row = (
            conn.execute(
                select(accounts)
                .join(sessions, sessions.c.account_id == accounts.c.id)
                .where(
                    accounts.c.id == claims["sub"],
                    accounts.c.active,
                    sessions.c.id == claims["sid"],
                    sessions.c.expires_at > now(),
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise unauthorized()
        return row
