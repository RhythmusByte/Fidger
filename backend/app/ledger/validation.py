from collections.abc import Mapping, Sequence

from bson import ObjectId

MAX_BSON_INTEGER = (2**63) - 1


def validate_journal_entries(
    entries: Sequence[Mapping[str, object]],
) -> None:
    if len(entries) < 2:
        raise ValueError("A journal transaction requires at least two entries")

    seen_accounts: set[ObjectId] = set()
    total_debit = 0
    total_credit = 0

    for index, entry in enumerate(entries):
        account_id = entry.get("account_id")

        if not isinstance(account_id, ObjectId):
            raise TypeError(f"Entry {index}: account_id must be an ObjectId")

        if account_id in seen_accounts:
            raise ValueError(f"Entry {index}: duplicate account_id")

        seen_accounts.add(account_id)

        debit = entry.get("debit_paise")
        credit = entry.get("credit_paise")

        for field, amount in (("debit_paise", debit), ("credit_paise", credit)):
            if type(amount) is not int:
                raise ValueError(f"Entry {index}: {field} must be an integer")

            if not 0 <= amount <= MAX_BSON_INTEGER:
                raise ValueError(f"Entry {index}: {field} is outside the valid range")

        if (debit > 0) == (credit > 0):
            raise ValueError(
                f"Entry {index}: exactly one of debit_paise or credit_paise must be positive"
            )

        total_debit += debit
        total_credit += credit

    if total_debit > MAX_BSON_INTEGER or total_credit > MAX_BSON_INTEGER:
        raise ValueError("Journal totals exceed the supported integer range")

    if total_debit == 0 or total_debit != total_credit:
        raise ValueError("Journal debits and credits must be equal and greater than zero")
