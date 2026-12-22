"""Маршруты чтения данных о заездах."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.features.marshal.route import require_marshalling_role
from app.features.user.route import get_current_user_id, require_admin
from app.repositories.run_repository import RunRepository
from app.services.run_service import RunService

from .schemas import RunResponse, UsersResponse

router = APIRouter(tags=["runs"])


def get_run_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RunService:
    """Создаёт сервис заездов.

    Args:
        session: Асинхронная сессия текущего запроса.

    Returns:
        Сервис чтения заездов и их участников.
    """
    return RunService(RunRepository(session))


@router.get(
    "/api/v1/run/users",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_marshalling_role)],
)
async def get_users(
    run_id: Annotated[int, Query(gt=0, le=2_147_483_647)],
    service: Annotated[RunService, Depends(get_run_service)],
) -> UsersResponse:
    """Возвращает участников, записанных на тот же интервал, что и заезд.

    Маршрут доступен пользователям с ролью admin или marshal.

    Args:
        run_id: ID заезда.
        service: Сервис чтения участников.

    Returns:
        Список пользователей с активной записью на интервал.

    Raises:
        HTTPException: HTTP 404, если заезд не найден.
    """
    users = await service.get_users(run_id)
    if users is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Run not found")
    return UsersResponse.model_validate({"users": users}, from_attributes=True)


@router.get(
    "/api/v1/runs",
    status_code=status.HTTP_200_OK,
)
async def get_runs(
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[RunService, Depends(get_run_service)],
) -> RunResponse:
    """Возвращает заезды текущего пользователя.

    Args:
        user_id: Внутренний ID пользователя из access-токена.
        service: Сервис чтения заездов.

    Returns:
        Заезды пользователя, включая отменённые, или пустой список.
    """
    runs = await service.get_runs(user_id)
    return RunResponse.model_validate({"runs": runs}, from_attributes=True)


@router.get(
    "/api/v1/runs/all",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
async def get_runs_by_day(
    day_id: Annotated[int, Query(gt=0, le=2_147_483_647)],
    service: Annotated[RunService, Depends(get_run_service)],
) -> RunResponse:
    """Возвращает все заезды рабочего дня администратору.

    Args:
        day_id: Внутренний ID рабочего дня.
        service: Сервис чтения заездов.

    Returns:
        Заезды дня, включая отменённые, или пустой список.
    """
    runs = await service.get_runs_by_day(day_id)
    return RunResponse.model_validate({"runs": runs}, from_attributes=True)
