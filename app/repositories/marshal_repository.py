"""Читает список маршалов и обновляет их назначения."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import DayDetails
from app.db.models import Role, User
from app.repositories.schedule_repository import ScheduleRepository


class MarshalRepository:
    """Работает с маршалами в базе данных.

    Args:
        session: Асинхронная сессия текущего запроса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_all_marshals(self) -> list[int]:
        """Читает список пользователей с ролью marshal.

        Returns:
            ID маршалов в порядке возрастания.
        """
        statement = select(User.id).where(User.role.has(Role.name == "marshal")).order_by(User.id)
        return list(await self.session.scalars(statement))

    async def set_marshall_on_day(
        self, day_id: int, marshall_id: int | None
    ) -> DayDetails | None:
        """Обновляет назначение на день, сохраняя его дату.

        Args:
            day_id: Идентификатор дня.
            marshall_id: ID маршала или None для снятия назначения.

        Returns:
            Обновлённый день или None, если запись отсутствует.

        Raises:
            DayAlreadyExistsError: У маршала уже есть день на эту дату.
            InvalidMarshallError: Пользователь отсутствует или не является маршалом.
        """
        return await ScheduleRepository(self.session).update_day(
            day_id, marshall_id=marshall_id
        )
