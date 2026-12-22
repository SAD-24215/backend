"""Схемы ответа с расписанием картинг-центра."""

from datetime import date, time
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class HourModel(BaseModel):
    """Интервал расписания.

    Attributes:
        start_time: Время начала интервала.
        end_time: Время окончания интервала.
        id: Идентификатор интервала в базе данных.
    """

    start_time: time
    end_time: time
    id: int


class RunModel(BaseModel):
    """Поля заезда в недельном расписании.

    Attributes:
        id: Идентификатор заезда.
        available_hours_ids: Идентификаторы интервалов заезда.
        day_id: Идентификатор рабочего дня заезда.
        is_cancelled: Признак отмены.
    """

    id: int
    available_hours_ids: list[int]
    day_id: int
    is_cancelled: bool


class DayModel(BaseModel):
    """Расписание одной календарной даты.

    Attributes:
        id: ID записи рабочего дня в базе данных.
        date: Дата.
        hours: Интервалы по времени начала. Пустой список, если их нет.
        marshal_id: ID маршала для записи дня или None.
        runs: Заезды на эту дату, включая отменённые.
    """

    id: int
    date: date
    hours: list[HourModel]
    marshal_id: int | None
    runs: list[RunModel]


class WeekResponse(BaseModel):
    """Расписание текущей недели.

    Attributes:
        days: Рабочие дни текущей недели по возрастанию даты.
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


class CreateHourPayload(BaseModel):
    """Время интервала и рабочий день для его создания.

    Attributes:
        start_time: Время начала интервала.
        end_time: Время окончания интервала.
        day_id: Идентификатор рабочего дня.
    """

    start_time: time
    end_time: time
    day_id: int = Field(gt=0, le=2_147_483_647)

    @model_validator(mode="after")
    def validate_interval(self) -> Self:
        """Проверяет границы интервала в пределах одного рабочего дня.

        Returns:
            Проверенная схема интервала.

        Raises:
            ValueError: Указан часовой пояс или конец не позже начала.
        """
        if self.start_time.tzinfo is not None or self.end_time.tzinfo is not None:
            raise ValueError("Use local times without a time zone")
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time")
        return self


class UpdateHourPayload(CreateHourPayload):
    """Обновлённые поля существующего интервала.

    Attributes:
        id: Идентификатор обновляемого интервала.
    """

    id: int = Field(gt=0, le=2_147_483_647)


class HourResponse(HourModel):
    """Интервал с идентификаторами в базе данных.

    Attributes:
        day_id: Идентификатор рабочего дня.
    """

    model_config = ConfigDict(from_attributes=True)

    day_id: int
