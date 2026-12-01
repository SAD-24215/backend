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

    async def get_week(self) -> list[ScheduleDay]:
        """Формирует расписание с понедельника по воскресенье.

        Returns:
            Семь дат с интервалами или None, если на неделе нет рабочих дней.
        """
        today = date.today()
        start = today - timedelta(days=today.weekday())

        week = []
        for offset in range(7):
            day_date = start + timedelta(days=offset)
            day = await self.repository.get_day(day_date)
            week.append(day)

        return week
