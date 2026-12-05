"""Маршруты списка маршалов и назначения на рабочий день."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.exceptions import DayAlreadyExistsError, InvalidMarshallError
from app.db.session import get_session
from app.features.schedule.schemas import DayResponse
from app.features.user.route import get_current_user_id, get_user_service
from app.repositories.marshal_repository import MarshalRepository
from app.services.marshal_service import MarshalService
from app.services.user_service import UserService

from .schemas import MarshalResponse, SetMarshallPayload

router = APIRouter(tags=["marshal"])


def get_marshal_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MarshalService:
    """Создаёт сервис маршалов.

    Args:
        session: Сессия текущего запроса.

    Returns:
        Сервис списка и назначений маршалов.
    """
    return MarshalService(MarshalRepository(session))


async def require_marshalling_role(
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> None:
    """Проверяет доступ к назначениям.

    Args:
        user_id: Внутренний ID пользователя из JWT.
        service: Сервис чтения текущей роли.

    Raises:
        HTTPException: HTTP 403, если роль отличается от admin и marshal.
    """
    if await service.get_role_name(user_id) not in ("admin", "marshal"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="Admin or marshal role required"
        )


@router.get("/api/v1/marshals", status_code=status.HTTP_200_OK)
async def get_all_marshals(
    service: Annotated[MarshalService, Depends(get_marshal_service)],
) -> list[MarshalResponse]:
    """Возвращает публичный список маршалов.

    Args:
        service: Сервис маршалов.

    Returns:
        Объекты с ID маршалов в порядке возрастания.
    """
    return [MarshalResponse(id=marshal_id) for marshal_id in await service.get_all_marshals()]


@router.post(
    "/api/v1/marshals/day",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_marshalling_role)],
)
async def set_marshall_on_day(
    payload: SetMarshallPayload,
    service: Annotated[MarshalService, Depends(get_marshal_service)],
) -> DayResponse:
    """Назначает маршала на рабочий день.

    Args:
        payload: ID рабочего дня и ID назначаемого маршала.
        service: Сервис маршалов.

    Returns:
        Рабочий день с новым назначением.

    Raises:
        HTTPException: HTTP 404, если дня нет, HTTP 422 при неверном назначении
            или HTTP 409 при конфликте дат.
    """
    try:
        day = await service.set_marshall_on_day(payload.day_id, payload.marshall_id)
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
    "/api/v1/marshals/day",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_marshalling_role)],
)
async def remove_marshall_from_day(
    day_id: Annotated[int, Query(gt=0, le=2_147_483_647)],
    service: Annotated[MarshalService, Depends(get_marshal_service)],
) -> DayResponse:
    """Снимает назначение маршала с рабочего дня.

    Args:
        day_id: Идентификатор рабочего дня.
        service: Сервис маршалов.

    Returns:
        Рабочий день с пустым назначением.

    Raises:
        HTTPException: HTTP 404, если день отсутствует.
    """
    day = await service.remove_marshall_from_day(day_id)
    if day is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Day not found")
    return DayResponse.model_validate(day)
