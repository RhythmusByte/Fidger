import importlib

import pytest

migration = importlib.import_module("app.migrations.versions.0001_initial_ledger")


class FakeCollection:
    def __init__(self, name):
        self.name = name
        self.documents = []
        self.indexes = []
        self.validator = None
        self.insert_count = 0
        self.fail_on_insert = None

    async def create_index(self, keys, **kwargs):
        self.indexes.append((keys, kwargs))
        return kwargs["name"]

    async def find_one(self, query):
        return next(
            (doc for doc in self.documents if all(doc.get(k) == v for k, v in query.items())),
            None,
        )

    async def insert_one(self, document):
        self.insert_count += 1

        if self.insert_count == self.fail_on_insert:
            raise RuntimeError("Simulated insert failure")

        self.documents.append(document)


class FakeDatabase:
    def __init__(self):
        self.collections = {}
        self.validators = {}

    def __getitem__(self, name):
        if name not in self.collections:
            self.collections[name] = FakeCollection(name)
        return self.collections[name]

    async def list_collection_names(self, filter=None):
        if filter is None:
            return list(self.collections)

        return [name for name in self.collections if name == filter.get("name")]

    async def create_collection(self, name, **options):
        if name in self.collections:
            raise RuntimeError(f"Collection {name} already exists")

        self.collections[name] = FakeCollection(name)
        self.validators[name] = options["validator"]

    async def command(self, command):
        name = command["collMod"]
        self.validators[name] = command["validator"]
        return {"ok": 1}


@pytest.mark.anyio
async def test_migration_creates_collections_indexes_and_accounts():
    database = FakeDatabase()

    await migration.upgrade(database)

    assert {"ledger_accounts", "ledger_transactions"} <= set(database.collections)
    assert len(database["ledger_accounts"].documents) == len(migration.SYSTEM_ACCOUNTS)
    assert len(database["ledger_accounts"].indexes) == 2
    assert len(database["ledger_transactions"].indexes) == 4
    assert "ledger_accounts" in database.validators
    assert "ledger_transactions" in database.validators


@pytest.mark.anyio
async def test_migration_can_be_run_twice_without_duplicate_accounts():
    database = FakeDatabase()

    await migration.upgrade(database)
    await migration.upgrade(database)

    accounts = database["ledger_accounts"].documents

    assert len(accounts) == len(migration.SYSTEM_ACCOUNTS)
    assert len({account["code"] for account in accounts}) == len(accounts)


@pytest.mark.anyio
async def test_migration_rejects_conflicting_system_account():
    database = FakeDatabase()

    await migration.upgrade(database)

    account = database["ledger_accounts"].documents[0]
    account["account_type"] = "expense"

    with pytest.raises(RuntimeError, match="conflicts"):
        await migration.upgrade(database)


@pytest.mark.anyio
async def test_migration_can_resume_after_partial_account_seeding():
    database = FakeDatabase()
    database["ledger_accounts"].fail_on_insert = 4

    with pytest.raises(RuntimeError, match="Simulated insert failure"):
        await migration.upgrade(database)

    database["ledger_accounts"].fail_on_insert = None

    await migration.upgrade(database)

    accounts = database["ledger_accounts"].documents

    assert len(accounts) == len(migration.SYSTEM_ACCOUNTS)
    assert len({account["code"] for account in accounts}) == len(accounts)
