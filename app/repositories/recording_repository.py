"""Создание и отмена записей на заезды."""

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import RecordingDetails
from app.consts.exceptions import RecordingConflictError
from app.db.models import AvailableHours, Cart, CartModel, Day, Run, RunCart, User


class RecordingRepository:
    """Работает с заездами и привязанными к ним картами.

    Args:
        session: Асинхронная сессия текущего запроса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record(
        self, *, user_id: int, hour_id: int, day_id: int, cart_id: int
    ) -> RecordingDetails | None:
        """Создаёт заезд и привязывает к нему выбранный карт в одной транзакции.

        Args:
            user_id: Идентификатор записываемого пользователя.
            hour_id: Идентификатор интервала.
            day_id: Идентификатор дня, к которому относится интервал.
            cart_id: Идентификатор выбранного карта.

        Returns:
            Созданный заезд или None, если пользователь, интервал на указанном
            дне или карт отсутствует.

        Raises:
            RecordingConflictError: Карт недоступен или занят на этом интервале.
        """
        async with self.session.begin():
            user = (
                select(User.id).where(User.id == user_id).with_for_update(read=True)
            )
            if await self.session.scalar(user) is None:
                return None

            slot_query = (
                select(Day.date, AvailableHours.start_time, AvailableHours.end_time)
                .select_from(AvailableHours)
                .join(Day, Day.id == AvailableHours.day_id)
                .where(AvailableHours.id == hour_id, Day.id == day_id)
                .with_for_update(read=True)
            )
            slot = (await self.session.execute(slot_query)).one_or_none()
            if slot is None:
                return None

            cart_query = (
                select(Cart.is_available, CartModel.price)
                .select_from(Cart)
                .join(CartModel, CartModel.id == Cart.cart_model_id)
                .where(Cart.id == cart_id)
                .with_for_update(of=Cart)
            )
            cart = (await self.session.execute(cart_query)).one_or_none()
            if cart is None:
                return None
            if not cart.is_available:
                raise RecordingConflictError("Cart is unavailable")

            booked = (
                select(RunCart.id)
                .join(Run, Run.id == RunCart.run_id)
                .join(AvailableHours, AvailableHours.id == Run.available_hours_id)
                .join(Day, Day.id == AvailableHours.day_id)
                .where(
                    RunCart.cart_id == cart_id,
                    Run.is_cancelled.is_(False),
                    Day.date == slot.date,
                    AvailableHours.start_time < slot.end_time,
                    AvailableHours.end_time > slot.start_time,
                )
                .exists()
            )
            if await self.session.scalar(select(booked)):
                raise RecordingConflictError("Карт уже бронирован")

            run = Run(
                customer_id=user_id,
                available_hours_id=hour_id,
                total_price=cart.price,
                is_cancelled=False,
                run_carts=[RunCart(cart_id=cart_id)],
            )
            self.session.add(run)
            await self.session.flush()
            return self._details(run)

    async def unrecord(self, *, run_id: int, user_id: int) -> RecordingDetails | None:
        """Отменяет заезд и удаляет связанные записи RunCart.

        Args:
            run_id: Идентификатор заезда.
            user_id: Идентификатор владельца записи.

        Returns:
            Отменённая запись или None, если у пользователя нет такого заезда.
        """
        statement = (
            update(Run)
            .where(Run.id == run_id, Run.customer_id == user_id)
            .values(is_cancelled=True)
            .returning(Run)
        )
        async with self.session.begin():
            run = (await self.session.scalars(statement)).one_or_none()
            if run is None:
                return None

            await self.session.execute(delete(RunCart).where(RunCart.run_id == run.id))
            return self._details(run)

    @staticmethod
    def _details(run: Run) -> RecordingDetails:
        return RecordingDetails(
            id=run.id,
            customer_id=run.customer_id,
            available_hours_id=run.available_hours_id,
            total_price=run.total_price,
            is_cancelled=run.is_cancelled,
        )
