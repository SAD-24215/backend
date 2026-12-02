"""Схемы списка маршалов и назначения на рабочий день."""

from pydantic import BaseModel, Field


class MarshalResponse(BaseModel):
    """Публичные данные маршала.

    Attributes:
        id: Внутренний ID маршала.
    """

    id: int


class SetMarshallPayload(BaseModel):
    """Данные для назначения маршала на день.

    Attributes:
        day_id: Идентификатор рабочего дня.
        marshall_id: Идентификатор маршала.
    """

    day_id: int = Field(gt=0, le=2_147_483_647)
    marshall_id: int = Field(gt=0, le=2_147_483_647)
