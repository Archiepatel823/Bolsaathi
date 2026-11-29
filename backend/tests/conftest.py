import pytest
from sqlalchemy.orm import sessionmaker
from app.database.session import make_engine
from app.models.entities import Base
from app.database.seed import seed
from app.services.commerce import create_session, dispatch


@pytest.fixture
def shop(tmp_path):
    engine = make_engine(f'sqlite:///{tmp_path / "test.db"}')
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    seed(factory)
    token = create_session(factory)['token']
    def run(name, args=None, key=None, trusted=False):
        return dispatch(token, name, args or {}, key, factory, trusted)
    run.factory, run.token, run.engine = factory, token, engine
    yield run
    engine.dispose()
