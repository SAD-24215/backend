"""Операции с картами, моделями и их доступностью."""

from sqlalchemy import Select, delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import AvailableCartModel, BookingSlot
from app.consts.exceptions import (
    CartInUseError,
    CartModelInUseError,
    CartModelNotFoundError,
)
from app.db.models import AvailableHours, Cart, CartModel, Day, Run, RunCart


class CartRepository:
    """Работает с картами и моделями в транзакции вызывающего кода.

    Args:
        session: Асинхронная сессия SQLAlchemy для текущего запроса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_booking_slot(
        self, *, day_id: int, hour_id: int, lock: bool = False
    ) -> BookingSlot | None:
        """Получает интервал указанного дня.

        Args:
            day_id: Идентификатор рабочего дня.
            hour_id: Идентификатор интервала.
            lock: Защищает дату и интервал от изменения до конца транзакции.

        Returns:
            Дата и время интервала или None, если он не относится к этому дню.
        """
        statement = (
            select(Day.date, AvailableHours.start_time, AvailableHours.end_time)
            .select_from(AvailableHours)
            .join(Day, Day.id == AvailableHours.day_id)
            .where(AvailableHours.id == hour_id, Day.id == day_id)
        )
        if lock:
            statement = statement.with_for_update(read=True)
        row = (await self.session.execute(statement)).one_or_none()
        if row is None:
            return None
        return BookingSlot(date=row.date, start_time=row.start_time, end_time=row.end_time)

    async def get_available_models(
        self, *, day_id: int, hour_id: int
    ) -> list[AvailableCartModel] | None:
        """Считает свободные карты по моделям.

        Args:
            day_id: Идентификатор рабочего дня.
            hour_id: Идентификатор интервала.

        Returns:
            Модели с количеством свободных картов или None, если интервал не найден.
        """
        slot = await self.get_booking_slot(day_id=day_id, hour_id=hour_id)
        if slot is None:
            return None

        available_carts = self._available_carts(slot).subquery()
        statement = (
            select(
                CartModel.id,
                CartModel.model,
                func.count(available_carts.c.id).label("available_count"),
            )
            .outerjoin(available_carts, available_carts.c.cart_model_id == CartModel.id)
            .group_by(CartModel.id, CartModel.model)
            .order_by(CartModel.id)
        )
        rows = await self.session.execute(statement)
        return [
            AvailableCartModel(
                cart_model_id=row.id, name=row.model, available_count=row.available_count
            )
            for row in rows
        ]

    async def lock_available_cart_id(
        self, cart_model_id: int, slot: BookingSlot
    ) -> int | None:
        """Выбирает свободный карт под блокировкой в текущей транзакции.

        Args:
            cart_model_id: Идентификатор нужной модели.
            slot: Дата и время записи.

        Returns:
            ID выбранного карта или None, если свободных картов нет.
        """
        candidates = (
            select(Cart.id)
            .where(Cart.cart_model_id == cart_model_id, Cart.is_available.is_(True))
            .order_by(Cart.id)
            .with_for_update()
        )
        cart_ids = (await self.session.scalars(candidates)).all()
        if not cart_ids:
            return None

        statement = (
            self._available_carts(slot)
            .where(Cart.id.in_(cart_ids))
            .order_by(Cart.id)
            .limit(1)
        )
        return await self.session.scalar(statement)

    @staticmethod
    def _available_carts(slot: BookingSlot) -> Select[tuple[int, int]]:
        """Формирует запрос доступных картов без пересекающихся активных заездов.

        Args:
            slot: Дата и границы интервала.

        Returns:
            Запрос, возвращающий ID карта и его модели.
        """
        booked = (
            select(RunCart.id)
            .join(Run, Run.id == RunCart.run_id)
            .join(AvailableHours, AvailableHours.id == Run.available_hours_id)
            .join(Day, Day.id == AvailableHours.day_id)
            .where(
                RunCart.cart_id == Cart.id,
                Run.is_cancelled.is_(False),
                Day.date == slot.date,
                AvailableHours.start_time < slot.end_time,
                AvailableHours.end_time > slot.start_time,
            )
            .correlate(Cart)
            .exists()
        )
        return select(Cart.id, Cart.cart_model_id).where(
            Cart.is_available.is_(True), ~booked
        )

    async def add_cart(self, *, cart_model_id: int, is_available: bool) -> int:
        """Добавляет карт в текущей транзакции.

        Args:
            cart_model_id: Идентификатор выбранной модели.
            is_available: Доступность нового карта.

        Returns:
            ID новой записи в таблице carts.

        Raises:
            CartModelNotFoundError: Выбранная модель отсутствует.
        """
        statement = (
            insert(Cart)
            .values(cart_model_id=cart_model_id, is_available=is_available)
            .returning(Cart.id)
        )
        try:
            result = await self.session.execute(statement)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise CartModelNotFoundError from exc
            raise
        return result.scalar_one()

    async def delete_cart(self, cart_id: int) -> bool:
        """Удаляет карт без связанных заездов.

        Args:
            cart_id: Идентификатор удаляемого карта.

        Returns:
            True при удалении, False при отсутствии карта.

        Raises:
            CartInUseError: Карт связан с заездом.
        """
        statement = delete(Cart).where(Cart.id == cart_id).returning(Cart.id)
        try:
            result = await self.session.execute(statement)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise CartInUseError from exc
            raise
        return result.scalar_one_or_none() is not None

    async def update_cart(
        self, cart_id: int, *, cart_model_id: int, is_available: bool
    ) -> bool:
        """Обновляет модель и доступность карта в текущей транзакции.

        Args:
            cart_id: Идентификатор обновляемого карта.
            cart_model_id: Идентификатор назначаемой модели.
            is_available: Новая доступность.

        Returns:
            True при обновлении, False при отсутствии карта.

        Raises:
            CartModelNotFoundError: Назначаемая модель отсутствует.
        """
        statement = (
            update(Cart)
            .where(Cart.id == cart_id)
            .values(cart_model_id=cart_model_id, is_available=is_available)
            .returning(Cart.id)
        )
        try:
            result = await self.session.execute(statement)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise CartModelNotFoundError from exc
            raise
        return result.scalar_one_or_none() is not None

    async def add_cart_model(self, *, name: str, description: str, price: int) -> int:
        """Добавляет модель карта в текущей транзакции.

        Args:
            name: Название модели.
            description: Описание модели.
            price: Цена модели.

        Returns:
            ID новой записи в таблице cart_models.
        """
        statement = (
            insert(CartModel)
            .values(model=name, description=description, price=price)
            .returning(CartModel.id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one()

    async def delete_cart_model(self, cart_model_id: int) -> bool:
        """Удаляет модель без связанных картов.

        Args:
            cart_model_id: Идентификатор удаляемой модели.

        Returns:
            True при удалении, False при отсутствии модели.

        Raises:
            CartModelInUseError: К модели привязаны карты.
        """
        statement = (
            delete(CartModel).where(CartModel.id == cart_model_id).returning(CartModel.id)
        )
        try:
            result = await self.session.execute(statement)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise CartModelInUseError from exc
            raise
        return result.scalar_one_or_none() is not None

    async def update_cart_model(
        self, cart_model_id: int, *, name: str, description: str, price: int
    ) -> bool:
        """Обновляет модель карта в текущей транзакции.

        Args:
            cart_model_id: Идентификатор обновляемой модели.
            name: Новое название.
            description: Новое описание.
            price: Новая цена.

        Returns:
            True при обновлении, False при отсутствии модели.
        """
        statement = (
            update(CartModel)
            .where(CartModel.id == cart_model_id)
            .values(model=name, description=description, price=price)
            .returning(CartModel.id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none() is not None
