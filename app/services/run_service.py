"""Чтение заездов и участников интервалов."""

from app.consts.dto import RunDetails, RunParticipant
from app.repositories.run_repository import RunRepository


class RunService:
    """Предоставляет данные заездов и их участников.

    Args:
        repository: Репозиторий заездов.
    """

    def __init__(self, repository: RunRepository) -> None:
        self.repository = repository

    async def get_runs(self, user_id: int) -> list[RunDetails]:
        """Получает заезды пользователя.

        Args:
            user_id: Внутренний ID пользователя.

        Returns:
            Список заездов или пустой список, если записей нет.
        """
        return await self.repository.get_runs(user_id)

    async def get_runs_by_day(self, day_id: int) -> list[RunDetails]:
        """Получает все заезды рабочего дня.

        Args:
            day_id: Внутренний ID рабочего дня.

        Returns:
            Список заездов, включая отменённые, или пустой список.
        """
        return await self.repository.get_runs_by_day(day_id)

    async def get_users(self, run_id: int) -> list[RunParticipant] | None:
        """Получает участников интервала заезда.

        Args:
            run_id: ID заезда.

        Returns:
            Участники с активной записью или None, если заезд отсутствует.
        """
        return await self.repository.get_users(run_id)
