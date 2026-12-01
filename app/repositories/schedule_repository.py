"""Чтение рабочих дней и их интервалов из базы данных."""

from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import DayDetails, ScheduleDay, ScheduleHour
from app.consts.exceptions import (
    DayAlreadyExistsError,
    DayInUseError,
    InvalidMarshallError,
)
from app.db.models import AvailableHours, Day, Role, User


class ScheduleRepository:
    """Читает расписание и сохраняет рабочие дни.

    Args:
        session: Асинхронная сессия SQLAlchemy для текущего запроса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_day(self, day_date: date) -> ScheduleDay | None:
        """Читает день и его интервалы.

        Args:
            day_date: Дата рабочего дня.

        Returns:
            День с уникальными интервалами или None, если даты нет в расписании.
        """
        statement = (
            select(AvailableHours.start_time, AvailableHours.end_time)
            .select_from(Day)
            .outerjoin(AvailableHours, AvailableHours.day_id == Day.id)
            .where(Day.date == day_date)
            .distinct()
            .order_by(AvailableHours.start_time, AvailableHours.end_time)
        )
        result = await self.session.execute(statement)
        rows = result.tuples().all()
        if not rows:
            return None

        hours = tuple(
            ScheduleHour(start_time=start_time, end_time=end_time)
            for start_time, end_time in rows
            if start_time is not None and end_time is not None
        )
        return ScheduleDay(date=day_date, hours=hours)

    async def get_day_by_id(self, day_id: int) -> DayDetails | None:
        """Получает поля рабочего дня по ID.

        Args:
            day_id: Идентификатор записи.

        Returns:
            Данные дня или None, если запись отсутствует.
        """
        day = await self.session.get(Day, day_id)
        if day is None:
            return None
        return DayDetails(id=day.id, date=day.date, marshall_id=day.marshall_id)

    async def add_day(self, *, day_date: date, marshall_id: int | None) -> DayDetails:
        """Создаёт рабочий день с выбранным назначением.

        Args:
            day_date: Дата нового дня.
            marshall_id: ID маршала или None.

        Returns:
            Данные созданного дня.

        Raises:
            DayAlreadyExistsError: У маршала уже есть день на эту дату.
            InvalidMarshallError: Пользователь не найден или его роль не marshal.
        """
        async with self.session.begin():
            return await self._save_day(Day(), day_date=day_date, marshall_id=marshall_id)

    async def update_day(
        self, day_id: int, *, day_date: date, marshall_id: int | None
    ) -> DayDetails | None:
        """Обновляет дату и назначение рабочего дня.

        Args:
            day_id: Идентификатор обновляемой записи.
            day_date: Новая дата.
            marshall_id: ID маршала или None для снятия назначения.

        Returns:
            Обновлённый день или None, если запись отсутствует.

        Raises:
            DayAlreadyExistsError: У маршала уже есть день на эту дату.
            InvalidMarshallError: Пользователь не найден или его роль не marshal.
        """
        async with self.session.begin():
            day = await self.session.get(Day, day_id, with_for_update=True)
            if day is None:
                return None
            return await self._save_day(day, day_date=day_date, marshall_id=marshall_id)

    async def delete_day(self, day_id: int) -> DayDetails | None:
        """Удаляет рабочий день по ID.

        Args:
            day_id: Идентификатор удаляемого дня.

        Returns:
            Поля удалённого дня или None, если запись отсутствует.

        Raises:
            DayInUseError: На день ссылаются другие записи.
        """
        statement = (
            delete(Day)
            .where(Day.id == day_id)
            .returning(Day.id, Day.date, Day.marshall_id)
        )
        try:
            async with self.session.begin():
                result = await self.session.execute(statement)
                row = result.one_or_none()
                if row is None:
                    return None
                return DayDetails(id=row.id, date=row.date, marshall_id=row.marshall_id)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise DayInUseError from exc
            raise

    async def _save_day(
        self, day: Day, *, day_date: date, marshall_id: int | None
    ) -> DayDetails:
        if marshall_id is not None:
            statement = (
                select(User.id)
                .where(User.id == marshall_id, User.role.has(Role.name == "marshal"))
                .with_for_update(read=True)
            )
            if await self.session.scalar(statement) is None:
                raise InvalidMarshallError

        day.date = day_date
        day.marshall_id = marshall_id
        self.session.add(day)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise DayAlreadyExistsError from exc
            raise
        return DayDetails(id=day.id, date=day.date, marshall_id=day.marshall_id)
