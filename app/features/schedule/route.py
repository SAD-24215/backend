"""Маршруты расписания картинг-центра."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.features.schedule.schemas import WeekResponse
from app.repositories.schedule_repository import ScheduleRepository
from app.services.schedule_service import ScheduleService

router = APIRouter(tags=["schedule"])


def get_schedule_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ScheduleRepository:
    """Создаёт репозиторий расписания с сессией текущего запроса."""
    return ScheduleRepository(session)


def get_schedule_service(
    repository: Annotated[ScheduleRepository, Depends(get_schedule_repository)],
) -> ScheduleService:
    """Создаёт сервис расписания для текущего запроса."""
    return ScheduleService(repository)


@router.get("/api/v1/shedule/week", status_code=status.HTTP_200_OK)
async def get_week(
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> WeekResponse:
    """Возвращает текущую неделю по локальной дате сервера.

    Args:
        service: Сервис чтения расписания.

    Returns:
        Семь дней с интервалами из базы данных. Для дат без интервалов
        поле hours содержит пустой список.

    Raises:
        HTTPException: HTTP 404, если в расписании нет дней на текущую неделю.
    """
    week = await service.get_week()

    if week is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No scheduled days for the current week",
        )

    return WeekResponse.model_validate({"days": week}, from_attributes=True)
