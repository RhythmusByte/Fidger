import pytest
from bson import ObjectId

from app.ledger.validation import validate_journal_entries


def valid_entries():
    return [
        {
            "account_id": ObjectId(),
            "debit_paise": 60000,
            "credit_paise": 0,
        },
        {
            "account_id": ObjectId(),
            "debit_paise": 0,
            "credit_paise": 60000,
        },
    ]


def test_valid_balanced_journal():
    validate_journal_entries(valid_entries())


def test_rejects_unbalanced_journal():
    entries = valid_entries()
    entries[1]["credit_paise"] = 50000

    with pytest.raises(ValueError, match="must be equal"):
        validate_journal_entries(entries)


def test_rejects_single_entry():
    with pytest.raises(ValueError, match="at least two"):
        validate_journal_entries(valid_entries()[:1])


def test_rejects_zero_value_entry():
    entries = valid_entries()
    entries[0]["debit_paise"] = 0

    with pytest.raises(ValueError, match="exactly one"):
        validate_journal_entries(entries)


def test_rejects_both_sides_positive():
    entries = valid_entries()
    entries[0]["credit_paise"] = 100

    with pytest.raises(ValueError, match="exactly one"):
        validate_journal_entries(entries)


def test_rejects_duplicate_accounts():
    entries = valid_entries()
    entries[1]["account_id"] = entries[0]["account_id"]

    with pytest.raises(ValueError, match="duplicate"):
        validate_journal_entries(entries)


def test_rejects_float_amounts():
    entries = valid_entries()
    entries[0]["debit_paise"] = 600.0

    with pytest.raises(ValueError, match="integer"):
        validate_journal_entries(entries)
