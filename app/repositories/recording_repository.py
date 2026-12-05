"""Создание и отмена записей на заезды."""

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import RecordingDetails
from app.consts.exceptions import RecordingConflictError
from app.db.models import CartModel, Run, RunCart, User
from app.repositories.cart_repository import CartRepository


class RecordingRepository:
    """Работает с заездами и привязанными к ним картами.

    Args:
        session: Асинхронная сессия текущего запроса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.carts = CartRepository(session)

    async def record(
        self, *, user_id: int, hour_id: int, day_id: int, cart_model_id: int
    ) -> RecordingDetails | None:
        """Создаёт заезд и подбирает свободный карт в одной транзакции.

        Args:
            user_id: Идентификатор записываемого пользователя.
            hour_id: Идентификатор интервала.
            day_id: Идентификатор дня, к которому относится интервал.
            cart_model_id: Идентификатор выбранной модели карта.

        Returns:
            Созданный заезд или None, если пользователь, интервал на указанном
            дне или модель отсутствует.

        Raises:
            RecordingConflictError: На этот интервал нет свободных картов модели.
        """
        async with self.session.begin():
            user = (
                select(User.id).where(User.id == user_id).with_for_update(read=True)
            )
            if await self.session.scalar(user) is None:
                return None

            slot = await self.carts.get_booking_slot(
                day_id=day_id, hour_id=hour_id, lock=True
            )
            if slot is None:
                return None

            price = await self.session.scalar(
                select(CartModel.price).where(CartModel.id == cart_model_id)
            )
            if price is None:
                return None
            cart_id = await self.carts.lock_available_cart_id(cart_model_id, slot)
            if cart_id is None:
                raise RecordingConflictError("Cart is unavailable")

            run = Run(
                customer_id=user_id,
                available_hours_id=hour_id,
                total_price=price,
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
        """Преобразует поля заезда в DTO для выдачи из репозитория."""
        return RecordingDetails(
            id=run.id,
            customer_id=run.customer_id,
            available_hours_id=run.available_hours_id,
            total_price=run.total_price,
            is_cancelled=run.is_cancelled,
        )
