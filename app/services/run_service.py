"""Чтение участников заезда."""

from app.consts.dto import RunParticipant
from app.repositories.run_repository import RunRepository


class RunService:
    """Предоставляет список участников заезда.

    Args:
        repository: Репозиторий заездов.
    """

    def __init__(self, repository: RunRepository) -> None:
        self.repository = repository

    async def get_users(self, run_id: int) -> list[RunParticipant] | None:
        """Получает участников интервала заезда.

        Args:
            run_id: ID заезда.

        Returns:
            Участники с активной записью или None, если заезд отсутствует.
        """
        return await self.repository.get_users(run_id)
