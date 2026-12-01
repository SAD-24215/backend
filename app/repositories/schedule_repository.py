"""Чтение рабочих дней и их интервалов из базы данных."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import ScheduleHour
from app.db.models import AvailableHours, Day


class ScheduleRepository:
    """Читает расписание на заданный период.

    Args:
        session: Асинхронная сессия SQLAlchemy для текущего запроса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_hours_by_date(
        self, *, start: date, end: date
    ) -> dict[date, list[ScheduleHour]]:
        """Получает уникальные интервалы для рабочих дней периода.

        Args:
            start: Начало периода включительно.
            end: Конец периода исключительно.

        Returns:
            Словарь дат из таблицы days с их интервалами. Даты без интервалов
            получают пустой список.
        """
        statement = (
            select(Day.date, AvailableHours.start_time, AvailableHours.end_time)
            .outerjoin(AvailableHours, AvailableHours.day_id == Day.id)
            .where(Day.date >= start, Day.date < end)
            .distinct()
            .order_by(Day.date, AvailableHours.start_time, AvailableHours.end_time)
        )
        result = await self.session.execute(statement)
        hours_by_date: dict[date, list[ScheduleHour]] = {}
        for day_date, start_time, end_time in result.tuples():
            hours = hours_by_date.setdefault(day_date, [])
            if start_time is not None and end_time is not None:
                hours.append(ScheduleHour(start_time=start_time, end_time=end_time))
        return hours_by_date
