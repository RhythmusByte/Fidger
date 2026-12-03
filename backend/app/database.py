from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase


async def check_database(database: AsyncDatabase) -> bool:
    await database.command("ping")
    return True


def create_mongo_client(uri: str) -> AsyncMongoClient:
    return AsyncMongoClient(
        uri,
        serverSelectionTimeoutMS=3000,
    )
