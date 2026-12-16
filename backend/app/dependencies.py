from fastapi import Depends, Request
from fastapi.security import HTTPBearer

from .auth import unauthorized
from .errors import DomainError

bearer = HTTPBearer(auto_error=False)


def me(request: Request, credentials=Depends(bearer)):
    if credentials is None:
        raise unauthorized()
    with request.app.state.db.engine.connect() as conn:
        return request.app.state.auth.read(conn, credentials.credentials)


def admin(account=Depends(me)):
    if account["role"] != "admin":
        raise DomainError(403, "forbidden", "Administrator access is required.")
    return account
