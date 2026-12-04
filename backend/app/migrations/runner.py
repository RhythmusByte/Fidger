import importlib
import pkgutil
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from pymongo.asynchronous.database import AsyncDatabase

from app.migrations import versions


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    upgrade: Callable[[AsyncDatabase], Awaitable[None]]


def discover_migrations() -> list[Migration]:
    migrations = []

    for item in pkgutil.iter_modules(versions.__path__):
        if item.name.startswith("_"):
            continue

        module = importlib.import_module(f"{versions.__name__}.{item.name}")

        migrations.append(
            Migration(
                version=module.VERSION,
                name=module.DESCRIPTION,
                upgrade=module.upgrade,
            )
        )

    migrations.sort(key=lambda migration: migration.version)

    numbers = [migration.version for migration in migrations]

    if any(version < 1 for version in numbers):
        raise ValueError("Migration versions must be positive")

    if len(numbers) != len(set(numbers)):
        raise ValueError("Duplicate migration versions detected")

    return migrations


async def run_migrations(database: AsyncDatabase) -> list[int]:
    migrations = discover_migrations()

    if not migrations:
        return []

    collection_names = await database.list_collection_names(filter={"name": "schema_versions"})

    if "schema_versions" not in collection_names:
        await database.create_collection("schema_versions")

    history = database["schema_versions"]

    await history.create_index(
        "version",
        unique=True,
        name="uq_schema_versions_version",
    )

    applied = set()

    async for record in history.find({}, {"version": 1}):
        applied.add(record["version"])

    completed = []

    for migration in migrations:
        if migration.version in applied:
            continue

        print(f"Applying migration {migration.version}: {migration.name}")

        await migration.upgrade(database)

        await history.insert_one(
            {
                "version": migration.version,
                "name": migration.name,
                "applied_at": datetime.now(UTC),
            }
        )

        completed.append(migration.version)

    return completed
