from datetime import UTC, date, datetime
from typing import Any

from bson import ObjectId
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.ledger.validation import validate_journal_entries


async def post_transaction(
    database: AsyncDatabase,
    *,
    effective_date: str,
    description: str,
    source: dict[str, str],
    entries: list[dict[str, Any]],
    idempotency_key: str,
    session: AsyncClientSession | None = None,
) -> ObjectId:
    """Validate and persist an immutable, balanced ledger transaction."""

    try:
        parsed_date = date.fromisoformat(effective_date)
    except (TypeError, ValueError):
        raise ValueError("effective_date must use YYYY-MM-DD format") from None

    if parsed_date.isoformat() != effective_date:
        raise ValueError("effective_date must use YYYY-MM-DD format")

    if not description or len(description) > 500:
        raise ValueError("description must contain 1–500 characters")

    if not isinstance(source, dict) or not source.get("module") or not source.get("record_id"):
        raise ValueError("source requires module and record_id")

    if not idempotency_key or len(idempotency_key) > 200:
        raise ValueError("idempotency_key must contain 1–200 characters")

    validate_journal_entries(entries)

    account_ids = [entry["account_id"] for entry in entries]
    accounts = (
        await database["ledger_accounts"]
        .find(
            {
                "_id": {"$in": account_ids},
                "is_active": True,
            },
            {"_id": 1},
        )
        .to_list(length=len(account_ids))
    )

    if len(accounts) != len(account_ids):
        raise ValueError("One or more ledger accounts do not exist or are inactive")

    transaction = {
        "effective_date": effective_date,
        "description": description,
        "source": {
            "module": source["module"],
            "record_id": source["record_id"],
        },
        "entries": [
            {
                "account_id": entry["account_id"],
                "debit_paise": entry["debit_paise"],
                "credit_paise": entry["credit_paise"],
            }
            for entry in entries
        ],
        "idempotency_key": idempotency_key,
        "status": "posted",
        "created_at": datetime.now(UTC),
    }

    existing = await database["ledger_transactions"].find_one(
        {"idempotency_key": idempotency_key}, session=session
    )

    if existing is not None:
        if any(
            existing.get(field) != transaction[field]
            for field in (
                "effective_date",
                "description",
                "source",
                "entries",
            )
        ):
            raise ValueError("Idempotency key already used for a different transaction")
        return existing["_id"]

    try:
        result = await database["ledger_transactions"].insert_one(transaction, session=session)
        return result.inserted_id
    except DuplicateKeyError:
        if session is not None:
            raise

        # Another request may have posted the same key concurrently.
        existing = await database["ledger_transactions"].find_one(
            {"idempotency_key": idempotency_key}
        )

        if existing is None or any(
            existing.get(field) != transaction[field]
            for field in ("effective_date", "description", "source", "entries")
        ):
            raise ValueError("Idempotency key already used for a different transaction") from None

        return existing["_id"]
