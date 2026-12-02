from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from src.config import get_settings


def test_database_stamped_with_published_long_revision_can_upgrade(tmp_path, monkeypatch):
    database_url = f"sqlite:///{tmp_path / 'legacy_revision.sqlite'}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    engine = create_engine(database_url)

    try:
        config = Config("alembic.ini")
        command.upgrade(config, "0001_create_tasks")
        command.upgrade(config, "0002_drop_task_idx")

        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE alembic_version "
                    "SET version_num = :legacy_revision"
                ),
                {"legacy_revision": "0002_drop_redundant_task_id_index"},
            )

        command.upgrade(config, "0003_users_task_owner")

        with engine.connect() as connection:
            current_revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            task_columns = {
                column["name"] for column in inspect(connection).get_columns("tasks")
            }

        assert current_revision == "0003_users_task_owner"
        assert "user_id" in task_columns
    finally:
        engine.dispose()
        get_settings.cache_clear()
