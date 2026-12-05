"""Список маршалов и их назначения на рабочие дни."""

from app.consts.dto import DayDetails
from app.repositories.marshal_repository import MarshalRepository


class MarshalService:
    """Работает со списком маршалов и назначениями.

    Args:
        repository: Репозиторий маршалов.
    """

    def __init__(self, repository: MarshalRepository) -> None:
        self.repository = repository

    async def get_all_marshals(self) -> list[int]:
        """Получает список маршалов.

        Returns:
            ID маршалов в порядке возрастания.
        """
        return await self.repository.get_all_marshals()

    async def set_marshall_on_day(
        self, day_id: int, marshall_id: int
    ) -> DayDetails | None:
        """Назначает маршала на рабочий день.

        Args:
            day_id: Идентификатор дня.
            marshall_id: Идентификатор маршала.

        Returns:
            Обновлённый день или None, если запись отсутствует.

        Raises:
            DayAlreadyExistsError: У маршала уже есть день на эту дату.
            InvalidMarshallError: Пользователь отсутствует или не является маршалом.
        """
        return await self.repository.set_marshall_on_day(day_id, marshall_id)

    async def remove_marshall_from_day(self, day_id: int) -> DayDetails | None:
        """Снимает назначение маршала.

        Args:
            day_id: Идентификатор дня.

        Returns:
            Обновлённый день или None, если запись отсутствует.
        """
        return await self.repository.set_marshall_on_day(day_id, None)
