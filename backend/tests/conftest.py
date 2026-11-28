import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["KEYCLOAK_ISSUER"] = "http://localhost:8080/realms/secure-access"
os.environ["KEYCLOAK_AUDIENCE"] = "secure-access-frontend"

import pytest
from fastapi.testclient import TestClient

from backend.database import Base, engine
from backend.main import app


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client

