from contextlib import contextmanager
from datetime import UTC, datetime
from time import monotonic
from uuid import uuid4

from prometheus_client import Histogram
from sqlalchemy import create_engine, event

sql_duration = Histogram("shipscale_database_statement_seconds", "Database statement duration", ["operation"])


def now():
    return datetime.now(UTC).replace(tzinfo=None)


def new_id():
    return uuid4().hex


class Database:
    def __init__(self, url):
        self.sqlite = url.startswith("sqlite")
        self.engine = create_engine(
            url,
            pool_pre_ping=True,
            **(
                {"connect_args": {"timeout": 30}}
                if self.sqlite
                else {
                    "connect_args": {
                        "connect_timeout": 5,
                        "options": "-c statement_timeout=15000 -c lock_timeout=10000",
                    },
                    "pool_size": 10,
                    "max_overflow": 20,
                    "pool_timeout": 10,
                }
            ),
        )
        if self.sqlite:
            event.listen(self.engine, "connect", self.configure_sqlite)
        event.listen(self.engine, "before_cursor_execute", self.begin_timing)
        event.listen(self.engine, "after_cursor_execute", self.finish_timing)

    @staticmethod
    def begin_timing(_conn, _cursor, _statement, _parameters, context, _many):
        context.shipscale_started = monotonic()

    @staticmethod
    def finish_timing(_conn, _cursor, statement, _parameters, context, _many):
        operation = statement.lstrip().split(maxsplit=1)[0].upper()
        if operation in {"SELECT", "INSERT", "UPDATE", "DELETE"}:
            sql_duration.labels(operation).observe(monotonic() - context.shipscale_started)

    @staticmethod
    def configure_sqlite(connection, _):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    @contextmanager
    def write(self):
        with self.engine.begin() as conn:
            if self.sqlite:
                conn.exec_driver_sql("BEGIN IMMEDIATE")
            yield conn
