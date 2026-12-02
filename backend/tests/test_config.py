import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_requires_own_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production")
    assert Settings(environment="production", jwt_secret="x" * 40).environment == "production"
