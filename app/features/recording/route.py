"""Маршруты записи на заезд и её отмены."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import CartsDict
from app.consts.exceptions import RecordingConflictError
from app.db.session import get_session
from app.features.user.route import get_current_user_id, get_user_service
from app.repositories.recording_repository import RecordingRepository
from app.services.recording_service import RecordingService
from app.services.user_service import UserService

from .schemas import RecordingResponse, RecordPayload, UnrecordQuery

router = APIRouter(tags=["recording"])


def get_recording_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RecordingService:
    """Создаёт сервис записи на заезд.

    Args:
        session: Сессия текущего запроса.

    Returns:
        Сервис создания и отмены записей на заезд.
    """
    return RecordingService(RecordingRepository(session))


async def _require_owner_or_admin(
    actor_id: int, user_id: int, users: UserService
) -> None:
    """Проверяет право записывать пользователя или отменять его запись.

    Args:
        actor_id: ID инициатора запроса из access-токена.
        user_id: ID пользователя, чья запись затронута.
        users: Сервис чтения роли инициатора.

    Raises:
        HTTPException: HTTP 403, если инициатор не владелец и не администратор.
    """
    if actor_id != user_id and not await users.is_admin(actor_id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="Owner or administrator required"
        )


@router.post(
    "/api/v1/recordings",
    status_code=status.HTTP_201_CREATED,
)
async def record(
    payload: RecordPayload,
    actor_id: Annotated[int, Depends(get_current_user_id)],
    users: Annotated[UserService, Depends(get_user_service)],
    service: Annotated[RecordingService, Depends(get_recording_service)],
) -> RecordingResponse:
    """Записывает пользователя на заезд.

    Args:
        payload: ID пользователя, интервала, рабочего дня и список картов.
        actor_id: ID инициатора из access-токена.
        users: Сервис проверки роли администратора.
        service: Сервис записи на заезд.

    Returns:
        Поля созданного заезда.

    Raises:
        HTTPException: HTTP 403 при отсутствии доступа, HTTP 404 при отсутствии
            связанных данных или HTTP 409, если нет свободных картов.
    """
    await _require_owner_or_admin(actor_id, payload.user_id, users)
    carts_dict = [
        CartsDict(card_model_id=item.card_model_id, count=item.count)
        for item in payload.carts
    ]
    try:
        recording = await service.record(
            user_id=payload.user_id,
            hour_id=payload.hour_id,
            day_id=payload.day_id,
            carts_dict=carts_dict,
        )
    except RecordingConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if recording is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="User, day, hour or cart model not found"
        )
    return RecordingResponse.model_validate(recording)


@router.delete(
    "/api/v1/recordings",
    status_code=status.HTTP_200_OK,
)
async def unrecord(
    params: Annotated[UnrecordQuery, Query()],
    actor_id: Annotated[int, Depends(get_current_user_id)],
    users: Annotated[UserService, Depends(get_user_service)],
    service: Annotated[RecordingService, Depends(get_recording_service)],
) -> RecordingResponse:
    """Отменяет запись пользователя и освобождает закреплённые карты.

    Args:
        params: ID заезда и владельца записи.
        actor_id: ID инициатора из access-токена.
        users: Сервис проверки роли администратора.
        service: Сервис отмены записи.

    Returns:
        Поля заезда с признаком отмены.

    Raises:
        HTTPException: HTTP 403 при отсутствии доступа или HTTP 404,
            если у пользователя нет такого заезда.
    """
    await _require_owner_or_admin(actor_id, params.user_id, users)
    recording = await service.unrecord(run_id=params.run_id, user_id=params.user_id)
    if recording is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Run not found")
    return RecordingResponse.model_validate(recording)
