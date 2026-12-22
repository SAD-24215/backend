from dataclasses import dataclass
from datetime import date, time

from app.features.recording.schemas import PositiveId


@dataclass(frozen=True)
class UserIdentity:
    """Идентификаторы пользователя, которые нужны после регистрации или входа.

    Attributes:
        id: Внутренний ID пользователя в базе данных.
        system_id: Системный UUID аккаунта.
    """

    id: int
    system_id: str


@dataclass(frozen=True)
class CartCenterInfo:
    address: str
    rules: str


@dataclass(frozen=True)
class CartModelInfo:
    """Данные модели карты и количество её экземпляров."""

    cart_model_id: int
    name: str
    description: str
    price: int
    cart_count: int


@dataclass(frozen=True)
class ScheduleHour:
    """Идентификатор, начало и конец интервала в расписании."""

    start_time: time
    end_time: time
    id: int


@dataclass(frozen=True)
class ScheduleRun:
    """Поля заезда в недельном расписании.

    Attributes:
        id: Идентификатор заезда.
        available_hours_ids: Идентификаторы интервалов заезда.
        day_id: Идентификатор рабочего дня.
        is_cancelled: Признак отмены.
    """

    id: int
    available_hours_ids: tuple[int, ...]
    day_id: int
    is_cancelled: bool


@dataclass(frozen=True)
class ScheduleDay:
    """Календарная дата, её интервалы и заезды."""

    id: int
    date: date
    hours: tuple[ScheduleHour, ...]
    marshal_id: int | None
    runs: tuple[ScheduleRun, ...] = ()


@dataclass(frozen=True)
class DayDetails:
    """Дата и назначение маршала для записи Day.

    Attributes:
        id: Внутренний ID записи.
        date: Дата рабочего дня.
        marshall_id: ID маршала или None, если он не назначен.
    """

    id: int
    date: date
    marshall_id: int | None


@dataclass(frozen=True)
class HourDetails(ScheduleHour):
    """Интервал расписания с идентификаторами в базе данных.

    Attributes:
        day_id: Идентификатор рабочего дня.
    """

    day_id: int


@dataclass(frozen=True)
class RecordingDetails:
    """Поля записи на заезд.

    Attributes:
        id: Идентификатор заезда.
        customer_id: Идентификатор записанного пользователя.
        available_hours_id: Идентификатор интервала.
        total_price: Цена при создании записи.
        is_cancelled: Признак отмены.
    """

    id: int
    customer_id: int
    available_hours_id: int
    total_price: int
    is_cancelled: bool


@dataclass(frozen=True)
class BookingSlot:
    """Дата и время интервала для подбора свободного карта."""

    date: date
    start_time: time
    end_time: time


@dataclass(frozen=True)
class AvailableCartModel:
    """Модель и количество свободных картов на заданный интервал."""

    cart_model_id: int
    name: str
    available_count: int


@dataclass(frozen=True)
class CartsDict:
    card_model_id: PositiveId
    count: int


@dataclass(frozen=True)
class FoundedUser:
    login: str
    id: PositiveId


@dataclass(frozen=True)
class RunParticipant:
    """Пользователь, записанный на интервал заезда.

    Attributes:
        user_id: Внутренний ID пользователя.
        user_login: Email или None для аккаунта без email.
    """

    user_id: int
    user_login: str | None


@dataclass(frozen=True)
class RunDay:
    """Рабочий день заезда."""

    id: int
    date: date


@dataclass(frozen=True)
class RunCartDetails:
    """Карт заезда и данные его модели."""

    cart_id: int
    cart_model_description: str
    cart_model: str


@dataclass(frozen=True)
class RunDetails:
    """Заезд с интервалом, рабочим днём и закреплёнными картами."""

    id: int
    available_hours: list[ScheduleHour]
    day: RunDay
    total_price: int
    is_cancelled: bool
    carts: list[RunCartDetails]
    user_login: str | None
