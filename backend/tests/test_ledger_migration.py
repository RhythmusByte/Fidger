import importlib

from app.migrations.runner import discover_migrations

migration = importlib.import_module("app.migrations.versions.0001_initial_ledger")


def test_initial_migration_is_discovered():
    migrations = discover_migrations()

    assert len(migrations) == 1
    assert migrations[0].version == 1
    assert migrations[0].name == "Create initial ledger collections and system accounts"


def test_transaction_schema_requires_posted_status():
    required = migration.TRANSACTION_SCHEMA["required"]
    properties = migration.TRANSACTION_SCHEMA["properties"]

    assert "status" in required
    assert properties["status"] == {"enum": ["posted"]}


def test_system_account_codes_are_unique():
    codes = [account[0] for account in migration.SYSTEM_ACCOUNTS]

    assert len(codes) == len(set(codes))


def test_system_account_definitions_are_valid():
    valid_types = {"asset", "liability", "equity", "income", "expense"}
    valid_balances = {"debit", "credit"}

    for code, name, account_type, normal_balance in migration.SYSTEM_ACCOUNTS:
        assert code
        assert name
        assert account_type in valid_types
        assert normal_balance in valid_balances


def test_account_codes_follow_expected_format():
    for code, *_ in migration.SYSTEM_ACCOUNTS:
        assert code == code.upper()
        assert all(character.isalnum() or character in ":_-" for character in code)
