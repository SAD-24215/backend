"""Читает заезды и участников интервалов."""

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.consts.dto import RunCartDetails, RunDay, RunDetails, RunParticipant, ScheduleHour
from app.db.models import AvailableHours, Cart, Run, RunCart, User


class RunRepository:
    """Читает заезды и участников расписания.

    Args:
        session: Асинхронная сессия текущего запроса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_runs(self, user_id: int) -> list[RunDetails]:
        """Читает заезды указанного пользователя с днём, интервалом и картами.

        Args:
            user_id: Внутренний ID владельца заездов.

        Returns:
            Заезды по убыванию ID, включая отменённые.
        """
        return await self._fetch_runs(select(Run).where(Run.customer_id == user_id))

    async def get_runs_by_day(self, day_id: int) -> list[RunDetails]:
        """Читает заезды на всех интервалах указанного рабочего дня.

        Args:
            day_id: Внутренний ID рабочего дня.

        Returns:
            Заезды по убыванию ID, включая отменённые.
        """
        statement = select(Run).where(
            Run.available_hours.has(AvailableHours.day_id == day_id)
        )
        return await self._fetch_runs(statement)

    async def _fetch_runs(self, statement: Select[tuple[Run]]) -> list[RunDetails]:
        """Загружает связанные данные и собирает DTO заездов."""
        statement = (
            statement
            .options(
                joinedload(Run.customer).load_only(User.email),
                joinedload(Run.available_hours).joinedload(AvailableHours.day),
                joinedload(Run.run_carts).joinedload(RunCart.cart).joinedload(Cart.cart_model),
            )
            .order_by(Run.id.desc())
        )
        runs = (await self.session.scalars(statement)).unique().all()
        return [self._run_details(run) for run in runs]

    @staticmethod
    def _run_details(run: Run) -> RunDetails:
        """Собирает поля заезда из загруженных связей."""
        hour = run.available_hours
        return RunDetails(
            id=run.id,
            available_hours=[
                ScheduleHour(id=hour.id, start_time=hour.start_time, end_time=hour.end_time)
            ],
            day=RunDay(id=hour.day.id, date=hour.day.date),
            total_price=run.total_price,
            is_cancelled=run.is_cancelled,
            carts=[
                RunCartDetails(
                    cart_id=link.cart_id,
                    cart_model_description=link.cart.cart_model.description,
                    cart_model=link.cart.cart_model.model,
                )
                for link in sorted(run.run_carts, key=lambda link: link.cart_id)
            ],
            user_login=run.customer.email,
        )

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
