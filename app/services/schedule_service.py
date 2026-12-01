"""Расписание и рабочие дни картинг-центра."""

from datetime import date, timedelta

from app.consts.dto import DayDetails, ScheduleDay
from app.repositories.schedule_repository import ScheduleRepository


class ScheduleService:
    """Формирует календарную неделю и управляет рабочими днями.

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

        week = []
        has_scheduled_day = False
        for offset in range(7):
            day_date = start + timedelta(days=offset)
            day = await self.repository.get_day(day_date)
            if day is None:
                day = ScheduleDay(date=day_date, hours=())
            else:
                has_scheduled_day = True
            week.append(day)

        return week if has_scheduled_day else None

    async def get_day_by_id(self, day_id: int) -> DayDetails | None:
        """Читает запись рабочего дня.

        Args:
            day_id: Идентификатор записи.

        Returns:
            Данные дня или None, если запись отсутствует.
        """
        return await self.repository.get_day_by_id(day_id)

    async def add_day(self, *, day_date: date, marshall_id: int | None) -> DayDetails:
        """Создаёт рабочий день.

        Args:
            day_date: Дата рабочего дня.
            marshall_id: ID маршала или None.

        Returns:
            Данные созданного дня.

        Raises:
            DayAlreadyExistsError: У маршала уже есть день на эту дату.
            InvalidMarshallError: Пользователь не найден или его роль не marshal.
        """
        return await self.repository.add_day(day_date=day_date, marshall_id=marshall_id)

    async def update_day(
        self, day_id: int, *, day_date: date, marshall_id: int | None
    ) -> DayDetails | None:
        """Меняет дату и назначение маршала.

        Args:
            day_id: Идентификатор обновляемого дня.
            day_date: Новая дата.
            marshall_id: ID маршала или None для снятия назначения.

        Returns:
            Обновлённый день или None, если запись отсутствует.

        Raises:
            DayAlreadyExistsError: У маршала уже есть день на эту дату.
            InvalidMarshallError: Пользователь не найден или его роль не marshal.
        """
        return await self.repository.update_day(
            day_id, day_date=day_date, marshall_id=marshall_id
        )

    async def delete_day(self, day_id: int) -> DayDetails | None:
        """Удаляет рабочий день.

        Args:
            day_id: Идентификатор удаляемого дня.

        Returns:
            Удалённый день или None, если запись отсутствует.

        Raises:
            DayInUseError: На день ссылаются другие записи.
        """
        return await self.repository.delete_day(day_id)
