"""Маршруты расписания картинг-центра."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.exceptions import (
    DayAlreadyExistsError,
    DayInUseError,
    InvalidMarshallError,
)
from app.db.session import get_session
from app.features.schedule.schemas import (
    AddDayPayload,
    DayResponse,
    UpdateDayPayload,
    WeekResponse,
)
from app.features.user.route import require_admin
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


@router.get(
    "/api/v1/shedule/day",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
async def get_day(
    day_id: Annotated[int, Query(gt=0, le=2_147_483_647)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> DayResponse:
    """Возвращает рабочий день по ID.

    Args:
        day_id: Идентификатор дня.
        service: Сервис расписания.

    Returns:
        ID, дата и назначение маршала.

    Raises:
        HTTPException: HTTP 404, если день не найден.
    """
    day = await service.get_day_by_id(day_id)
    if day is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Day not found")
    return DayResponse.model_validate(day)


@router.post(
    "/api/v1/shedule/day",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def add_day(
    payload: AddDayPayload,
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> DayResponse:
    """Создаёт рабочий день.

    Args:
        payload: Дата рабочего дня и необязательное назначение маршала.
        service: Сервис расписания.

    Returns:
        ID, дата и назначение маршала для созданного дня.

    Raises:
        HTTPException: HTTP 422 при неверном назначении, HTTP 409 при конфликте.
    """
    try:
        day = await service.add_day(
            day_date=payload.date, marshall_id=payload.marshall_id
        )
    except InvalidMarshallError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="marshall_id must reference a marshal",
        ) from exc
    except DayAlreadyExistsError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Marshal already has a day on this date"
        ) from exc
    return DayResponse.model_validate(day)


@router.put(
    "/api/v1/shedule/day",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
async def update_day(
    payload: UpdateDayPayload,
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> DayResponse:
    """Обновляет рабочий день по ID из тела запроса.

    Args:
        payload: ID, новая дата и назначение маршала.
        service: Сервис расписания.

    Returns:
        Обновлённые поля дня.

    Raises:
        HTTPException: HTTP 404 при отсутствии дня, HTTP 422 при неверном
            назначении или HTTP 409 при конфликте.
    """
    try:
        day = await service.update_day(
            payload.id, day_date=payload.date, marshall_id=payload.marshall_id
        )
    except InvalidMarshallError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="marshall_id must reference a marshal",
        ) from exc
    except DayAlreadyExistsError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Marshal already has a day on this date"
        ) from exc
    if day is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Day not found")
    return DayResponse.model_validate(day)


@router.delete(
    "/api/v1/shedule/day",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
async def delete_day(
    day_id: Annotated[int, Query(gt=0, le=2_147_483_647)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> DayResponse:
    """Удаляет рабочий день по ID.

    Args:
        day_id: Идентификатор удаляемого дня.
        service: Сервис расписания.

    Returns:
        Поля удалённого дня.

    Raises:
        HTTPException: HTTP 404, если день отсутствует, или HTTP 409,
            если на день ссылаются другие записи.
    """
    try:
        day = await service.delete_day(day_id)
    except DayInUseError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Day is linked to other records"
        ) from exc
    if day is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Day not found")
    return DayResponse.model_validate(day)
