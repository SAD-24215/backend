"""Расписание картинг-центра на текущую неделю."""

from datetime import date, timedelta

from app.consts.dto import ScheduleDay
from app.repositories.schedule_repository import ScheduleRepository


class ScheduleService:
    """Формирует календарную неделю по локальной дате сервера.

    Args:
        repository: Репозиторий рабочих дней.
    """

    def __init__(self, repository: ScheduleRepository) -> None:
        self.repository = repository

    async def get_week(self) -> list[ScheduleDay] | None:
        """Формирует расписание с понедельника по воскресенье.

        Returns:
            Семь дат с интервалами или None, если на неделе нет рабочих дней.
        """
        today = date.today()
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=7)
        hours_by_date = await self.repository.get_hours_by_date(start=start, end=end)
        if not hours_by_date:
            return None

        week = []
        for offset in range(7):
            day_date = start + timedelta(days=offset)
            hours = tuple(hours_by_date.get(day_date, []))
            week.append(ScheduleDay(date=day_date, hours=hours))
        return week
