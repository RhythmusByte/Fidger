from datetime import UTC, datetime

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

VERSION = 1
DESCRIPTION = "Create initial ledger collections and system accounts"


ACCOUNT_SCHEMA = {
    "bsonType": "object",
    "required": [
        "code",
        "name",
        "account_type",
        "normal_balance",
        "is_system",
        "is_active",
        "created_at",
        "updated_at",
    ],
    "properties": {
        "code": {
            "bsonType": "string",
            "pattern": "^[A-Z][A-Z0-9:_-]{1,63}$",
        },
        "name": {"bsonType": "string", "minLength": 1, "maxLength": 120},
        "account_type": {"enum": ["asset", "liability", "equity", "income", "expense"]},
        "normal_balance": {"enum": ["debit", "credit"]},
        "is_system": {"bsonType": "bool"},
        "is_active": {"bsonType": "bool"},
        "parent_code": {"bsonType": "string"},
        "description": {"bsonType": "string", "maxLength": 500},
        "created_at": {"bsonType": "date"},
        "updated_at": {"bsonType": "date"},
    },
}


TRANSACTION_SCHEMA = {
    "bsonType": "object",
    "required": [
        "effective_date",
        "description",
        "source",
        "entries",
        "idempotency_key",
        "status",
        "created_at",
    ],
    "properties": {
        "effective_date": {
            "bsonType": "string",
            "pattern": r"^\d{4}-\d{2}-\d{2}$",
        },
        "status": {"enum": ["posted"]},
        "description": {
            "bsonType": "string",
            "minLength": 1,
            "maxLength": 500,
        },
        "source": {
            "bsonType": "object",
            "required": ["module", "record_id"],
            "properties": {
                "module": {"bsonType": "string", "minLength": 1},
                "record_id": {"bsonType": "string", "minLength": 1},
            },
        },
        "entries": {
            "bsonType": "array",
            "minItems": 2,
            "items": {
                "bsonType": "object",
                "required": ["account_id", "debit_paise", "credit_paise"],
                "properties": {
                    "account_id": {"bsonType": "objectId"},
                    "debit_paise": {
                        "bsonType": ["int", "long"],
                        "minimum": 0,
                    },
                    "credit_paise": {
                        "bsonType": ["int", "long"],
                        "minimum": 0,
                    },
                },
                "additionalProperties": False,
            },
        },
        "idempotency_key": {
            "bsonType": "string",
            "minLength": 1,
            "maxLength": 200,
        },
        "reverses_transaction_id": {"bsonType": "objectId"},
        "created_at": {"bsonType": "date"},
    },
}


SYSTEM_ACCOUNTS = [
    ("ASSET:SALARY_RECEIVABLE", "Salary receivable", "asset", "debit"),
    ("ASSET:OVERTIME_RECEIVABLE", "Overtime receivable", "asset", "debit"),
    (
        "LIABILITY:UNALLOCATED_SALARY_ADVANCES",
        "Unallocated salary advances",
        "liability",
        "credit",
    ),
    ("LIABILITY:LOANS_PAYABLE", "Loans payable", "liability", "credit"),
    ("LIABILITY:CREDIT_CARD_PAYABLE", "Credit card payable", "liability", "credit"),
    ("EQUITY:OPENING_BALANCE", "Opening balance equity", "equity", "credit"),
    ("INCOME:SALARY", "Salary income", "income", "credit"),
    ("INCOME:OVERTIME", "Overtime income", "income", "credit"),
    ("INCOME:OTHER", "Other income", "income", "credit"),
    ("EXPENSE:GENERAL", "General expenses", "expense", "debit"),
    ("EXPENSE:INTEREST", "Interest expenses", "expense", "debit"),
    ("EXPENSE:FEES", "Fees and charges", "expense", "debit"),
]


async def _ensure_collection(
    database: AsyncDatabase,
    name: str,
    schema: dict,
) -> None:
    existing = await database.list_collection_names(filter={"name": name})

    options = {
        "validator": {"$jsonSchema": schema},
        "validationLevel": "strict",
        "validationAction": "error",
    }

    if name not in existing:
        await database.create_collection(name, **options)
    else:
        await database.command({"collMod": name, **options})


async def _seed_system_accounts(database: AsyncDatabase) -> None:
    collection = database["ledger_accounts"]
    now = datetime.now(UTC)

    for code, name, account_type, normal_balance in SYSTEM_ACCOUNTS:
        existing = await collection.find_one({"code": code})

        if existing is not None:
            if (
                existing["account_type"] != account_type
                or existing["normal_balance"] != normal_balance
                or existing.get("is_system") is not True
            ):
                raise RuntimeError(
                    f"Existing account {code} conflicts with the system account definition"
                )
            continue

        await collection.insert_one(
            {
                "_id": ObjectId(),
                "code": code,
                "name": name,
                "account_type": account_type,
                "normal_balance": normal_balance,
                "is_system": True,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
        )


async def upgrade(database: AsyncDatabase) -> None:
    await _ensure_collection(database, "ledger_accounts", ACCOUNT_SCHEMA)
    await _ensure_collection(database, "ledger_transactions", TRANSACTION_SCHEMA)

    accounts = database["ledger_accounts"]
    transactions = database["ledger_transactions"]

    await accounts.create_index(
        [("code", ASCENDING)],
        unique=True,
        name="uq_ledger_accounts_code",
    )

    await accounts.create_index(
        [("account_type", ASCENDING), ("is_active", ASCENDING)],
        name="ix_ledger_accounts_type_active",
    )

    await transactions.create_index(
        [("idempotency_key", ASCENDING)],
        unique=True,
        name="uq_ledger_transactions_idempotency",
    )

    await transactions.create_index(
        [("effective_date", DESCENDING)],
        name="ix_ledger_transactions_effective_date",
    )

    await transactions.create_index(
        [("entries.account_id", ASCENDING), ("effective_date", DESCENDING)],
        name="ix_ledger_transactions_account_date",
    )

    await transactions.create_index(
        [("reverses_transaction_id", ASCENDING)],
        unique=True,
        sparse=True,
        name="uq_ledger_transactions_reversal",
    )

    await _seed_system_accounts(database)
