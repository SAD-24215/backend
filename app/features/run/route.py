"""Маршруты чтения данных о заездах."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.features.user.route import require_admin
from app.repositories.run_repository import RunRepository
from app.services.run_service import RunService

from .schemas import UsersResponse

router = APIRouter(tags=["runs"])


def get_run_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RunService:
    """Создаёт сервис заездов.

    Args:
        session: Асинхронная сессия текущего запроса.

    Returns:
        Сервис чтения участников заезда.
    """
    return RunService(RunRepository(session))


@router.get(
    "/api/v1/run/users",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
async def get_users(
    run_id: Annotated[int, Query(gt=0, le=2_147_483_647)],
    service: Annotated[RunService, Depends(get_run_service)],
) -> UsersResponse:
    """Возвращает участников, записанных на тот же интервал, что и заезд.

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
