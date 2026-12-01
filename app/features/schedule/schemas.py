"""Схемы ответа с расписанием картинг-центра."""

from datetime import date, time
from pydantic import BaseModel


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
