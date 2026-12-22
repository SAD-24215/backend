"""Чтение рабочих дней и их интервалов из базы данных."""

from datetime import date, time

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import DayDetails, HourDetails, ScheduleDay, ScheduleHour, ScheduleRun
from app.consts.exceptions import (
    DayAlreadyExistsError,
    DayInUseError,
    DayNotFoundError,
    HourAlreadyExistsError,
    HourInUseError,
    InvalidMarshallError,
)
from app.db.models import AvailableHours, Day, Role, Run, User


class ScheduleRepository:
    """Читает расписание и сохраняет рабочие дни.

    Args:
        session: Асинхронная сессия SQLAlchemy для текущего запроса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_day(self, day_date: date) -> ScheduleDay | None:
        """Читает интервалы и заезды указанной даты.

        Args:
            day_date: Дата рабочего дня.

        Returns:
            День с отсортированными интервалами и заездами или None, если даты нет.
            При нескольких записях на одну дату ID дня и маршала берутся
            из первой строки результата, а интервалы и заезды — со всех записей.
        """
        statement = (
            select(
                Day.id,
                Day.marshall_id,
                AvailableHours.id,
                AvailableHours.start_time,
                AvailableHours.end_time,
                Run.id,
                Run.is_cancelled,
            )
            .select_from(Day)
            .outerjoin(AvailableHours, AvailableHours.day_id == Day.id)
            .outerjoin(Run, Run.available_hours_id == AvailableHours.id)
            .where(Day.date == day_date)
            .order_by(
                AvailableHours.start_time, AvailableHours.end_time, AvailableHours.id, Run.id
            )
        )
        result = await self.session.execute(statement)
        rows = result.tuples().all()
        if not rows:
            return None

        day_id, marshal_id, *_ = rows[0]
        hours: dict[int, ScheduleHour] = {}
        runs: list[ScheduleRun] = []
        for row_day_id, _, hour_id, start_time, end_time, run_id, is_cancelled in rows:
            if hour_id is None:
                continue
            if hour_id not in hours:
                hours[hour_id] = ScheduleHour(
                    id=hour_id, start_time=start_time, end_time=end_time
                )
            if run_id is not None:
                runs.append(
                    ScheduleRun(
                        id=run_id,
                        available_hours_ids=(hour_id,),
                        day_id=row_day_id,
                        is_cancelled=is_cancelled,
                    )
                )
        return ScheduleDay(
            id=day_id,
            date=day_date,
            hours=tuple(hours.values()),
            marshal_id=marshal_id,
            runs=tuple(runs),
        )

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
            return await self._save_day(
                Day(), day_date=day_date, marshall_id=marshall_id
            )

    async def update_day(
        self, day_id: int, *, day_date: date | None = None, marshall_id: int | None
    ) -> DayDetails | None:
        """Обновляет дату и назначение рабочего дня.

        Args:
            day_id: Идентификатор обновляемой записи.
            day_date: Новая дата. Если не задана, сохраняется текущая.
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
            return await self._save_day(
                day,
                day_date=day.date if day_date is None else day_date,
                marshall_id=marshall_id,
            )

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
        """Сохраняет дату и назначение в открытой транзакции.

        Args:
            day: Новая или существующая запись дня.
            day_date: Дата рабочего дня.
            marshall_id: ID маршала или None для дня без назначения.

        Returns:
            Сохранённые поля дня.

        Raises:
            DayAlreadyExistsError: У маршала уже есть день на эту дату.
            InvalidMarshallError: Пользователь отсутствует или не является маршалом.
        """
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

    async def get_hour(self, hour_id: int) -> HourDetails | None:
        """Читает интервал по ID.

        Args:
            hour_id: Идентификатор интервала.

        Returns:
            Поля интервала или None, если запись отсутствует.
        """
        hour = await self.session.get(AvailableHours, hour_id)
        return self._hour_details(hour) if hour is not None else None

    async def create_hour(
        self, *, day_id: int, start_time: time, end_time: time
    ) -> HourDetails:
        """Добавляет интервал к рабочему дню.

        Args:
            day_id: Идентификатор рабочего дня.
            start_time: Начало интервала.
            end_time: Конец интервала.

        Returns:
            Поля созданного интервала.

        Raises:
            DayNotFoundError: Рабочий день отсутствует.
            HourAlreadyExistsError: Такой интервал уже есть у рабочего дня.
        """
        async with self.session.begin():
            return await self._save_hour(
                AvailableHours(),
                day_id=day_id,
                start_time=start_time,
                end_time=end_time,
            )

    async def update_hour(
        self, hour_id: int, *, day_id: int, start_time: time, end_time: time
    ) -> HourDetails | None:
        """Обновляет день и время интервала.

        Args:
            hour_id: Идентификатор обновляемого интервала.
            day_id: Идентификатор рабочего дня.
            start_time: Новое начало интервала.
            end_time: Новый конец интервала.

        Returns:
            Обновлённый интервал или None, если запись отсутствует.

        Raises:
            DayNotFoundError: Рабочий день отсутствует.
            HourAlreadyExistsError: Такой интервал уже есть у рабочего дня.
        """
        async with self.session.begin():
            hour = await self.session.get(AvailableHours, hour_id, with_for_update=True)
            if hour is None:
                return None
            return await self._save_hour(
                hour, day_id=day_id, start_time=start_time, end_time=end_time
            )

    async def delete_hour(self, hour_id: int) -> HourDetails | None:
        """Удаляет интервал по ID.

        Args:
            hour_id: Идентификатор удаляемого интервала.

        Returns:
            Поля удалённого интервала или None, если запись отсутствует.

        Raises:
            HourInUseError: На интервал ссылается заезд.
        """
        statement = (
            delete(AvailableHours)
            .where(AvailableHours.id == hour_id)
            .returning(
                AvailableHours.id,
                AvailableHours.day_id,
                AvailableHours.start_time,
                AvailableHours.end_time,
            )
        )
        try:
            async with self.session.begin():
                result = await self.session.execute(statement)
                row = result.one_or_none()
                if row is None:
                    return None
                return HourDetails(
                    id=row.id,
                    day_id=row.day_id,
                    start_time=row.start_time,
                    end_time=row.end_time,
                )
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise HourInUseError from exc
            raise

    async def _save_hour(
        self, hour: AvailableHours, *, day_id: int, start_time: time, end_time: time
    ) -> HourDetails:
        """Сохраняет интервал в открытой транзакции.

        Args:
            hour: Новая или существующая запись интервала.
            day_id: Идентификатор рабочего дня.
            start_time: Начало интервала.
            end_time: Конец интервала.

        Returns:
            Сохранённые поля интервала.

        Raises:
            DayNotFoundError: Рабочий день отсутствует.
            HourAlreadyExistsError: Такой интервал уже есть у рабочего дня.
        """
        hour.day_id = day_id
        hour.start_time = start_time
        hour.end_time = end_time
        self.session.add(hour)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            sqlstate = getattr(exc.orig, "sqlstate", None)
            if sqlstate == "23503":
                raise DayNotFoundError from exc
            if sqlstate == "23505":
                raise HourAlreadyExistsError from exc
            raise
        return self._hour_details(hour)

    @staticmethod
    def _hour_details(hour: AvailableHours) -> HourDetails:
        """Преобразует интервал БД в DTO для выдачи из репозитория."""
        return HourDetails(
            id=hour.id,
            day_id=hour.day_id,
            start_time=hour.start_time,
            end_time=hour.end_time,
        )
