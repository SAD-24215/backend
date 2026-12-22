"""Схемы ответа со списком участников заезда."""

from pydantic import BaseModel


class UserModel(BaseModel):
    """Данные участника заезда.

    Attributes:
        user_id: Внутренний ID пользователя.
        user_login: Email или None для аккаунта без email.
    """

    user_id: int
    user_login: str | None


class UsersResponse(BaseModel):
    """Список участников интервала заезда.

    Attributes:
        users: Пользователи с активной записью на интервал.
    """

    users: list[UserModel]
