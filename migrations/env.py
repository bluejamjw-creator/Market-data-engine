"""Alembic environment: connects with the application's normalised DATABASE_URL."""
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.database import describe_database_target, get_database_url
from app.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(url=get_database_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = get_database_url()
    print(f"Applying migrations to {describe_database_target(url)}")
    connectable = create_engine(url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        # Compatibility repair for existing PostgreSQL installations.
        # Widen only the affected column; preserve all recorded outcomes.
        if connection.dialect.name == "postgresql":
            from sqlalchemy import text
            with connection.begin():
                length = connection.execute(text(
                    "SELECT character_maximum_length FROM information_schema.columns "
                    "WHERE table_schema = current_schema() AND table_name = 'candidate_outcomes' "
                    "AND column_name = 'outcome'"
                )).scalar_one_or_none()
                if length is not None and length < 64:
                    connection.execute(text(
                        "ALTER TABLE candidate_outcomes ALTER COLUMN outcome TYPE VARCHAR(64)"
                    ))
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
