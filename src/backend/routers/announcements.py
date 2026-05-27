"""
Announcement endpoints for the High School Management System API
"""

from datetime import date
from typing import Optional, Dict, Any, List
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from ..database import announcements_collection, teachers_collection

router = APIRouter(
    prefix="/announcements",
    tags=["announcements"]
)


class AnnouncementBase(BaseModel):
    message: str = Field(..., min_length=3, max_length=280)
    starts_at: Optional[str] = None
    expires_at: str


class AnnouncementCreate(AnnouncementBase):
    pass


class AnnouncementUpdate(AnnouncementBase):
    pass


def validate_payload_dates(payload: AnnouncementBase) -> None:
    if payload.starts_at:
        try:
            start_date = date.fromisoformat(payload.starts_at)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail="starts_at must be in YYYY-MM-DD format"
            ) from exc
    else:
        start_date = None

    try:
        expires_date = date.fromisoformat(payload.expires_at)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="expires_at must be in YYYY-MM-DD format"
        ) from exc

    if start_date and expires_date < start_date:
        raise HTTPException(
            status_code=422,
            detail="expires_at must be on or after starts_at"
        )


def require_authenticated_teacher(teacher_username: Optional[str]) -> Dict[str, Any]:
    if not teacher_username:
        raise HTTPException(status_code=401, detail="Authentication required for this action")

    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(status_code=401, detail="Invalid teacher credentials")

    return teacher


@router.get("", response_model=List[Dict[str, Any]])
@router.get("/", response_model=List[Dict[str, Any]])
def get_active_announcements() -> List[Dict[str, Any]]:
    today_iso = date.today().isoformat()

    query = {
        "expires_at": {"$gte": today_iso},
        "$or": [
            {"starts_at": None},
            {"starts_at": ""},
            {"starts_at": {"$lte": today_iso}}
        ]
    }

    announcements = []
    for announcement in announcements_collection.find(query).sort(
        [("expires_at", 1), ("starts_at", 1), ("_id", 1)]
    ):
        announcements.append(
            {
                "id": announcement["_id"],
                "message": announcement["message"],
                "starts_at": announcement.get("starts_at"),
                "expires_at": announcement["expires_at"]
            }
        )

    return announcements


@router.get("/all", response_model=List[Dict[str, Any]])
def get_all_announcements(teacher_username: Optional[str] = Query(None)) -> List[Dict[str, Any]]:
    require_authenticated_teacher(teacher_username)

    announcements = []
    for announcement in announcements_collection.find().sort(
        [("expires_at", 1), ("starts_at", 1), ("_id", 1)]
    ):
        announcements.append(
            {
                "id": announcement["_id"],
                "message": announcement["message"],
                "starts_at": announcement.get("starts_at"),
                "expires_at": announcement["expires_at"]
            }
        )

    return announcements


@router.post("", response_model=Dict[str, Any])
@router.post("/", response_model=Dict[str, Any])
def create_announcement(
    payload: AnnouncementCreate,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, Any]:
    require_authenticated_teacher(teacher_username)
    validate_payload_dates(payload)

    announcement_id = f"ann-{uuid4().hex[:10]}"
    document = {
        "_id": announcement_id,
        "message": payload.message.strip(),
        "starts_at": payload.starts_at,
        "expires_at": payload.expires_at
    }
    announcements_collection.insert_one(document)

    return {
        "id": announcement_id,
        "message": document["message"],
        "starts_at": document["starts_at"],
        "expires_at": document["expires_at"]
    }


@router.put("/{announcement_id}", response_model=Dict[str, Any])
def update_announcement(
    announcement_id: str,
    payload: AnnouncementUpdate,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, Any]:
    require_authenticated_teacher(teacher_username)
    validate_payload_dates(payload)

    result = announcements_collection.update_one(
        {"_id": announcement_id},
        {
            "$set": {
                "message": payload.message.strip(),
                "starts_at": payload.starts_at,
                "expires_at": payload.expires_at
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    return {
        "id": announcement_id,
        "message": payload.message.strip(),
        "starts_at": payload.starts_at,
        "expires_at": payload.expires_at
    }


@router.delete("/{announcement_id}", response_model=Dict[str, str])
def delete_announcement(
    announcement_id: str,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, str]:
    require_authenticated_teacher(teacher_username)

    result = announcements_collection.delete_one({"_id": announcement_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    return {"message": "Announcement deleted successfully"}
