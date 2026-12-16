import os
import secrets
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app.config import Settings
from app.main import create_app
from app.models import metadata
from app.seed import seed_catalog


@pytest.fixture()
def system(tmp_path):
    pg_url = os.getenv("TEST_DATABASE_URL")
    test_schema = "shipscale_test_" + uuid4().hex
    settings = Settings(
        database=pg_url or f"sqlite:///{tmp_path / 'test.sqlite'}",
        secret=secrets.token_hex(32),
        redis_url="",
        broker="",
        api_limit=0,
        login_limit=0,
    )
    app = create_app(settings, start_local_worker=False)
    db = app.state.db
    if pg_url:
        with db.engine.begin() as connection:
            connection.execute(text(f"CREATE SCHEMA {test_schema}"))

        @event.listens_for(db.engine, "checkout")
        def isolate(connection, _record, _proxy):
            with connection.cursor() as cursor:
                cursor.execute(f"SET search_path TO {test_schema}")
            connection.commit()

    metadata.create_all(db.engine)
    with db.write() as conn:
        seed_catalog(conn)
    try:
        with TestClient(app) as client:
            yield app, client
    finally:
        if pg_url:
            with db.engine.begin() as connection:
                connection.execute(text(f"DROP SCHEMA {test_schema} CASCADE"))
        db.engine.dispose()
