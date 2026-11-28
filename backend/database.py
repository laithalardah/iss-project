"""Small SQLAlchemy setup used by the FastAPI endpoints."""

import os
import time

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://app_user:app_password@mysql:3306/app_db",
)

# SQLite is used only by the automated tests.
if DATABASE_URL == "sqlite+pysqlite:///:memory:":
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()


def create_tables():
    """Wait for MySQL and create the documents table if it is missing."""
    from . import models  # Importing the model registers its table with Base.

    for attempt in range(30):
        try:
            Base.metadata.create_all(bind=engine)
            return
        except OperationalError:
            if attempt == 29:
                raise
            time.sleep(2)


def get_db():
    """Give one database session to one request, then close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
