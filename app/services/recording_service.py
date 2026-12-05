"""Запись на заезд и её отмена."""

from app.consts.dto import RecordingDetails
from app.repositories.recording_repository import RecordingRepository


class RecordingService:
    """Создаёт и отменяет записи через репозиторий.

    Args:
        repository: Репозиторий записей на заезды.
    """

    def __init__(self, repository: RecordingRepository) -> None:
        self.repository = repository

    async def record(
        self, *, user_id: int, hour_id: int, day_id: int, cart_model_id: int
    ) -> RecordingDetails | None:
        """Записывает пользователя на заезд.

        Args:
            user_id: Идентификатор записываемого пользователя.
            hour_id: Идентификатор интервала.
            day_id: Идентификатор рабочего дня.
            cart_model_id: Идентификатор выбранной модели карта.

        Returns:
            Созданный заезд или None, если нужная запись отсутствует.

        Raises:
            RecordingConflictError: На этот интервал нет свободных картов модели.
        """
        return await self.repository.record(
            user_id=user_id,
            hour_id=hour_id,
            day_id=day_id,
            cart_model_id=cart_model_id,
        )

    async def unrecord(self, *, run_id: int, user_id: int) -> RecordingDetails | None:
        """Отменяет запись пользователя и освобождает закреплённые карты.

        Args:
            run_id: Идентификатор заезда.
            user_id: Идентификатор владельца записи.

        Returns:
            Отменённый заезд или None, если подходящей записи нет.
        """
        return await self.repository.unrecord(run_id=run_id, user_id=user_id)
