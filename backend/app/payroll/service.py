from bson import ObjectId
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.database import AsyncDatabase

from app.ledger.service import post_transaction

ATTENDANCE_MULTIPLIERS = {
    "present": 100,
    "half_day": 50,
    "leave": 0,
    "absent": 0,
}


async def record_salary_earning(
    database: AsyncDatabase,
    *,
    attendance_record_id: ObjectId,
    work_date: str,
    daily_wage_paise: int,
    attendance_status: str,
    session: AsyncClientSession | None = None,
) -> ObjectId | None:
    """Calculate and post salary earned for one attendance record."""

    if attendance_status not in ATTENDANCE_MULTIPLIERS:
        raise ValueError("Invalid attendance status")

    if type(daily_wage_paise) is not int or daily_wage_paise <= 0:
        raise ValueError("Daily wage must be a positive integer in paise")

    percentage = ATTENDANCE_MULTIPLIERS[attendance_status]
    earned_paise = (daily_wage_paise * percentage + 50) // 100

    if earned_paise == 0:
        return None

    accounts = database["ledger_accounts"]

    salary_receivable = await accounts.find_one(
        {"code": "ASSET:SALARY_RECEIVABLE", "is_active": True}, session=session
    )
    salary_income = await accounts.find_one(
        {"code": "INCOME:SALARY", "is_active": True}, session=session
    )

    if salary_receivable is None or salary_income is None:
        raise RuntimeError("Required salary ledger accounts are missing")

    return await post_transaction(
        database,
        effective_date=work_date,
        description=f"Salary earned for {work_date}",
        source={
            "module": "attendance",
            "record_id": str(attendance_record_id),
        },
        idempotency_key=f"salary:{attendance_record_id}",
        entries=[
            {
                "account_id": salary_receivable["_id"],
                "debit_paise": earned_paise,
                "credit_paise": 0,
            },
            {
                "account_id": salary_income["_id"],
                "debit_paise": 0,
                "credit_paise": earned_paise,
            },
        ],
        session=session,
    )
