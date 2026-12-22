"""Схемы записи на заезд и её отмены."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

PositiveId = Annotated[int, Field(gt=0, le=2_147_483_647)]


class CartsDict(BaseModel):
    card_model_id: PositiveId
    count: int


class RecordPayload(BaseModel):
    """Данные для записи пользователя на заезд.

    Attributes:
        user_id: Идентификатор записываемого пользователя.
        hour_id: Идентификатор интервала.
        day_id: Идентификатор рабочего дня.
        cart_model_id: Идентификатор выбранной модели карта.
    """

    user_id: PositiveId
    hour_id: PositiveId
    day_id: PositiveId
    carts: list[CartsDict]


class UnrecordQuery(BaseModel):
    """Параметры отмены записи.

    Attributes:
        run_id: Идентификатор заезда.
        user_id: Идентификатор владельца записи.
    """

    run_id: PositiveId
    user_id: PositiveId


class RecordingResponse(BaseModel):
    """Данные созданного или отменённого заезда.

    Attributes:
        id: Идентификатор заезда.
        customer_id: Идентификатор владельца записи.
        available_hours_id: Идентификатор интервала.
        total_price: Цена при записи.
        is_cancelled: Признак отмены.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    available_hours_id: int
    total_price: int
    is_cancelled: bool
