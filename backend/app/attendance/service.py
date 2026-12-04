from datetime import UTC, datetime

from pymongo import ASCENDING
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.database import AsyncDatabase

from app.payroll.service import record_salary_earning

ATTENDANCE_STATUSES = {"present", "half_day", "leave", "absent"}


async def ensure_attendance_indexes(database: AsyncDatabase) -> None:
    await database["attendance_records"].create_index(
        [("work_date", ASCENDING)],
        unique=True,
        name="uq_attendance_work_date",
    )


async def record_attendance(
    database: AsyncDatabase,
    *,
    work_date: str,
    status: str,
    daily_wage_paise: int,
    notes: str | None = None,
) -> dict:
    if status not in ATTENDANCE_STATUSES:
        raise ValueError("Invalid attendance status")

    if type(daily_wage_paise) is not int or daily_wage_paise <= 0:
        raise ValueError("Daily wage must be a positive integer in paise")

    async def create_records(session: AsyncClientSession) -> dict:
        existing = await database["attendance_records"].find_one(
            {"work_date": work_date},
            session=session,
        )
        if existing:
            raise ValueError("Attendance already exists for this date")

        now = datetime.now(UTC)
        record = {
            "work_date": work_date,
            "status": status,
            "daily_wage_paise": daily_wage_paise,
            "notes": notes,
            "created_at": now,
            "updated_at": now,
        }

        result = await database["attendance_records"].insert_one(
            record,
            session=session,
        )
        record["_id"] = result.inserted_id

        await record_salary_earning(
            database,
            attendance_record_id=result.inserted_id,
            work_date=work_date,
            daily_wage_paise=daily_wage_paise,
            attendance_status=status,
            session=session,
        )

        return record

    async with database.client.start_session() as session:
        return await session.with_transaction(create_records)
