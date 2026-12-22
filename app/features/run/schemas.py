"""Схемы ответа со списком заездов и их участников."""

from datetime import date, time

from pydantic import BaseModel


class UserModel(BaseModel):
    """Данные участника заезда.

    Attributes:
        user_id: Внутренний ID пользователя.
        user_login: Email или None для аккаунта без email.
    """

    user_id: int
    user_login: str | None


class AvailableHourModel(BaseModel):
    """Интервал заезда.

    Attributes:
        id: Идентификатор интервала.
        start_time: Время начала заезда.
        end_time: Время окончания заезда.
    """

    id: int
    start_time: time
    end_time: time


class DayModel(BaseModel):
    """Рабочий день заезда.

    Attributes:
        id: Идентификатор рабочего дня.
        date: Дата заезда.
    """

    id: int
    date: date


class CartModel(BaseModel):
    """Данные карта, закреплённого за заездом.

    Attributes:
        cart_id: Идентификатор карта.
        cart_model_description: Описание модели.
        cart_model: Название модели.
    """

    cart_id: int
    cart_model_description: str
    cart_model: str


class RunModel(BaseModel):
    """Заезд пользователя.

    Attributes:
        id: Идентификатор заезда.
        available_hours: Список с интервалом заезда.
        day: Рабочий день заезда.
        total_price: Цена заезда на момент записи.
        is_cancelled: Признак отмены.
        carts: Закреплённые карты.
        user_login: Email владельца записи или None для аккаунта без email.
    """

    id: int
    available_hours: list[AvailableHourModel]
    day: DayModel
    total_price: int
    is_cancelled: bool
    carts: list[CartModel]
    user_login: str | None


class RunResponse(BaseModel):
    """Список заездов.

    Attributes:
        runs: Заезды по условиям запроса, включая отменённые.
    """

    runs: list[RunModel]


class UsersResponse(BaseModel):
    """Список участников интервала заезда.

    Attributes:
        users: Пользователи с активной записью на интервал.
    """

    users: list[UserModel]
