import pytest
from services import db


@pytest.fixture(autouse=True)
def isolated_db(tmp_path):
    original_path = db._db_path
    db.init_db(str(tmp_path / "test.db"))
    yield
    db._db_path = original_path
