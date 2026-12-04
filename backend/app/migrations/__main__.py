import argparse
import asyncio

from app.config import get_settings
from app.database import create_mongo_client
from app.migrations.runner import discover_migrations, run_migrations


async def main() -> None:
    parser = argparse.ArgumentParser(description="Fidger database migrations")
    parser.add_argument(
        "--list",
        action="store_true",
        help="List registered migrations without connecting to MongoDB",
    )
    args = parser.parse_args()

    migrations = discover_migrations()

    if args.list:
        if not migrations:
            print("No migrations registered.")
        for migration in migrations:
            print(f"{migration.version}: {migration.name}")
        return

    settings = get_settings()

    if not settings.mongodb_uri:
        raise SystemExit("MONGODB_URI is not configured.")

    client = create_mongo_client(settings.mongodb_uri)

    try:
        await client.admin.command("ping")
        database = client[settings.mongodb_database]

        completed = await run_migrations(database)

        if completed:
            print(f"Applied migrations: {completed}")
        else:
            print("No pending migrations.")

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
