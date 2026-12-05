from datetime import date, time, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import DayDetails, HourDetails, ScheduleHour
from app.db.models import AvailableHours, Day, User
from app.repositories.schedule_repository import ScheduleRepository
from app.services.schedule_service import ScheduleService

pytestmark = pytest.mark.asyncio


@pytest.fixture
def schedule_service(db_session: AsyncSession) -> ScheduleService:
    return ScheduleService(ScheduleRepository(db_session))


@pytest.fixture
def fixed_week(work_date: date, monkeypatch: pytest.MonkeyPatch) -> date:
    class FixedDate(date):
        @classmethod
        def today(cls) -> date:
            return work_date + timedelta(days=2)

    monkeypatch.setattr("app.services.schedule_service.date", FixedDate)
    return work_date


async def test_week_includes_monday_and_sunday_but_not_next_week(
    schedule_service: ScheduleService, fixed_week: date, day: Day, slot: AvailableHours
) -> None:
    sunday = fixed_week + timedelta(days=6)
    await schedule_service.add_day(day_date=sunday, marshall_id=None)
    await schedule_service.add_day(day_date=sunday + timedelta(days=1), marshall_id=None)

    week = await schedule_service.get_week()

    assert [item.date for item in week] == [fixed_week, sunday]
    assert week[0].id == day.id
    assert week[0].hours == (ScheduleHour(id=slot.id, start_time=time(10), end_time=time(11)),)
    assert week[1].hours == ()


async def test_returns_empty_week_without_days(
    schedule_service: ScheduleService, fixed_week: date
) -> None:
    assert await schedule_service.get_week() == []


async def test_changes_marshal_and_deletes_day(
    schedule_service: ScheduleService,
    db_session: AsyncSession,
    work_date: date,
    marshal: User,
) -> None:
    day = await schedule_service.add_day(day_date=work_date, marshall_id=None)
    updated = await schedule_service.update_day(
        day.id, day_date=day.date, marshall_id=marshal.id
    )
    assert updated == DayDetails(id=day.id, date=work_date, marshall_id=marshal.id)
    async with db_session.begin():
        assert await schedule_service.get_day_by_id(day.id) == updated

    assert await schedule_service.delete_day(day.id) == updated
    assert await schedule_service.get_day_by_id(day.id) is None


async def test_manages_hours_of_working_day(
    schedule_service: ScheduleService, db_session: AsyncSession, day: Day
) -> None:
    hour = await schedule_service.create_hour(
        day_id=day.id, start_time=time(10), end_time=time(11)
    )
    updated = await schedule_service.update_hour(
        hour.id, day_id=day.id, start_time=time(11), end_time=time(12)
    )
    assert updated == HourDetails(
        id=hour.id, day_id=day.id, start_time=time(11), end_time=time(12)
    )
    async with db_session.begin():
        assert await schedule_service.get_hour(hour.id) == updated

    assert await schedule_service.delete_hour(hour.id) == updated
    assert await schedule_service.get_hour(hour.id) is None
