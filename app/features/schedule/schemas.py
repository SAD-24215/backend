"""Схемы ответа с расписанием картинг-центра."""

from datetime import date, time

from pydantic import BaseModel, ConfigDict, Field


class HourModel(BaseModel):
    """Интервал расписания.

    Attributes:
        start_time: Время начала интервала.
        end_time: Время окончания интервала.
    """

    start_time: time
    end_time: time


class DayModel(BaseModel):
    """Расписание одной календарной даты.

    Attributes:
        date: Дата.
        hours: Интервалы по времени начала. Пустой список, если их нет.
    """

    date: date
    hours: list[HourModel]


class WeekResponse(BaseModel):
    """Расписание текущей недели.

    Attributes:
        days: Семь дней с понедельника по воскресенье.
    """

    days: list[DayModel]


class AddDayPayload(BaseModel):
    """Данные для создания рабочего дня.

    Attributes:
        date: Дата рабочего дня.
        marshall_id: ID маршала. По умолчанию день создаётся без назначения.
    """

    date: date
    marshall_id: int | None = Field(default=None, gt=0, le=2_147_483_647)


class UpdateDayPayload(AddDayPayload):
    """Новая дата и назначение маршала для существующего дня.

    Attributes:
        id: Идентификатор обновляемого дня.
        marshall_id: ID маршала или None для снятия назначения.
    """

    id: int = Field(gt=0, le=2_147_483_647)
    marshall_id: int | None = Field(gt=0, le=2_147_483_647)


class DayResponse(BaseModel):
    """Поля рабочего дня.

    Attributes:
        id: Идентификатор записи в БД.
        date: Дата рабочего дня.
        marshall_id: ID назначенного маршала или None.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    date: date
    marshall_id: int | None
