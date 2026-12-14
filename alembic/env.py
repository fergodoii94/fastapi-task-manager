from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, inspect, pool, text

from src.config import get_settings
from src.database import Base
import src.models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# The original main-branch revision exceeded Alembic's default 32-character
# version_num column. New installs use the shorter ID; normalize SQLite
# databases already stamped with the original published ID before Alembic
# resolves the revision graph.
LEGACY_REVISION_ALIASES = {
    "0002_drop_redundant_task_id_index": "0002_drop_task_idx",
}


def normalize_legacy_revision_ids(connection) -> None:
    inspector = inspect(connection)
    if not inspector.has_table("alembic_version"):
        connection.commit()
        return

    columns = inspector.get_columns("alembic_version")
    version_column = next(
        (column for column in columns if column["name"] == "version_num"),
        None,
    )
    version_length = getattr(version_column["type"], "length", None)

    for legacy_revision, current_revision in LEGACY_REVISION_ALIASES.items():
        # PostgreSQL's default VARCHAR(32) could never contain the old
        # 33-character ID. SQLite does not enforce VARCHAR length declarations.
        if (
            connection.dialect.name == "postgresql"
            and version_length is not None
            and version_length < len(legacy_revision)
        ):
            continue
        connection.execute(
            text(
                "UPDATE alembic_version "
                "SET version_num = :current_revision "
                "WHERE version_num = :legacy_revision"
            ),
            {
                "current_revision": current_revision,
                "legacy_revision": legacy_revision,
            },
        )

    # Inspector reads and compatibility updates autobegin on SQLAlchemy 2.x.
    # Commit them before Alembic opens its migration transaction.
    connection.commit()
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        normalize_legacy_revision_ids(connection)
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
