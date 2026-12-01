"""Чтение рабочих дней и их интервалов из базы данных."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import ScheduleDay, ScheduleHour
from app.db.models import AvailableHours, Day


class ScheduleRepository:
    """Читает расписание по дате.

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
