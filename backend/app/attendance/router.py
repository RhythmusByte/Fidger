from datetime import date

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.attendance.service import record_attendance


router = APIRouter(prefix="/attendance", tags=["Attendance"])


class AttendanceInput(BaseModel):
    work_date: date
    status: str
    daily_wage_paise: int = Field(gt=0)
    notes: str | None = Field(default=None, max_length=500)


def serialize_record(record: dict) -> dict:
    return {
        "id": str(record["_id"]),
        "work_date": record["work_date"],
        "status": record["status"],
        "daily_wage_paise": record["daily_wage_paise"],
        "notes": record["notes"],
    }


@router.post("", status_code=201)
async def create_attendance(payload: AttendanceInput, request: Request):
    try:
        record = await record_attendance(
            request.app.state.database,
            work_date=payload.work_date.isoformat(),
            status=payload.status,
            daily_wage_paise=payload.daily_wage_paise,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Attendance already exists for this date",
        ) from None
    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Could not save attendance",
        ) from None

    return serialize_record(record)


@router.get("")
async def list_attendance(request: Request, start: date, end: date):
    if start > end:
        raise HTTPException(
            status_code=422,
            detail="start must be on or before end",
        )

    cursor = request.app.state.database["attendance_records"].find(
        {
            "work_date": {
                "$gte": start.isoformat(),
                "$lte": end.isoformat(),
            }
        }
    ).sort("work_date", -1)

    records = await cursor.to_list(length=500)

    return [serialize_record(record) for record in records]
