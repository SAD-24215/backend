"""Читает список участников заезда."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import RunParticipant
from app.db.models import Run, User


class RunRepository:
    """Читает участников по интервалу заезда.

    Args:
        session: Асинхронная сессия текущего запроса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_users(self, run_id: int) -> list[RunParticipant] | None:
        """Получает пользователей с активной записью на интервал заезда.

        Args:
            run_id: ID заезда, по которому определяется интервал.

        Returns:
            Список участников без повторов в порядке ID или None,
            если указанный заезд отсутствует.
        """
        hour_id = await self.session.scalar(
            select(Run.available_hours_id).where(Run.id == run_id)
        )
        if hour_id is None:
            return None

        statement = (
            select(User.id, User.email)
            .join(Run, Run.customer_id == User.id)
            .where(Run.available_hours_id == hour_id, Run.is_cancelled.is_(False))
            .distinct()
            .order_by(User.id)
        )
        result = await self.session.execute(statement)
        return [
            RunParticipant(user_id=user_id, user_login=email)
            for user_id, email in result.tuples()
        ]
