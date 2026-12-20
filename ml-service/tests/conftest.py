import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.engine import RecommendationEngine

DARK_KNIGHT = 155
AVATAR = 19995


@pytest.fixture(scope="session")
def engine() -> RecommendationEngine:
    return RecommendationEngine.from_artifacts(Settings.from_env())


@pytest.fixture(scope="session")
def client(engine):
    with TestClient(create_app(engine=engine)) as c:
        yield c
