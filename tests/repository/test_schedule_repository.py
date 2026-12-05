from datetime import date, time, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import DayDetails, HourDetails, ScheduleDay, ScheduleHour
from app.consts.exceptions import (
    DayAlreadyExistsError,
    DayInUseError,
    DayNotFoundError,
    HourAlreadyExistsError,
    HourInUseError,
    InvalidMarshallError,
)
from app.db.models import AvailableHours, Day, Run, User
from app.repositories.schedule_repository import ScheduleRepository

pytestmark = pytest.mark.asyncio


@pytest.fixture
def repository(db_session: AsyncSession) -> ScheduleRepository:
    return ScheduleRepository(db_session)


async def test_creates_updates_and_deletes_day_with_marshal(
    repository: ScheduleRepository, db_session: AsyncSession, work_date: date, marshal: User
) -> None:
    day = await repository.add_day(day_date=work_date, marshall_id=marshal.id)
    assert day == DayDetails(id=day.id, date=work_date, marshall_id=marshal.id)
    async with db_session.begin():
        assert await repository.get_day_by_id(day.id) == day

    new_date = work_date + timedelta(days=1)
    updated = await repository.update_day(day.id, day_date=new_date, marshall_id=None)
    assert updated == DayDetails(id=day.id, date=new_date, marshall_id=None)
    assert await repository.delete_day(day.id) == updated
    assert await repository.delete_day(day.id) is None
    assert await repository.update_day(day.id, day_date=new_date, marshall_id=None) is None
    assert await repository.get_day_by_id(day.id) is None


async def test_day_lookup_returns_sorted_slot_ids_and_empty_hours(
    repository: ScheduleRepository, db_session: AsyncSession, day: Day, slot: AvailableHours
) -> None:
    early = await repository.create_hour(day_id=day.id, start_time=time(9), end_time=time(10))
    no_hours_date = day.date + timedelta(days=1)
    no_hours = await repository.add_day(day_date=no_hours_date, marshall_id=None)

    async with db_session.begin():
        result = await repository.get_day(day.date)
        assert result == ScheduleDay(
            id=day.id,
            date=day.date,
            hours=(
                ScheduleHour(start_time=time(9), end_time=time(10), id=early.id),
                ScheduleHour(start_time=time(10), end_time=time(11), id=slot.id),
            ),
            marshal_id=None,
        )
        assert await repository.get_day(no_hours_date) == ScheduleDay(
            id=no_hours.id, date=no_hours_date, hours=(), marshal_id=None
        )
        assert await repository.get_day(day.date + timedelta(days=2)) is None


async def test_rejects_duplicate_marshal_day(
    repository: ScheduleRepository, work_date: date, marshal: User
) -> None:
    await repository.add_day(day_date=work_date, marshall_id=marshal.id)

    with pytest.raises(DayAlreadyExistsError):
        await repository.add_day(day_date=work_date, marshall_id=marshal.id)


async def test_rejects_assigning_customer_to_day(
    repository: ScheduleRepository, day: Day, customer: User
) -> None:
    with pytest.raises(InvalidMarshallError):
        await repository.update_day(day.id, day_date=day.date, marshall_id=customer.id)


async def test_cannot_delete_day_with_hours(
    repository: ScheduleRepository, day: Day, slot: AvailableHours
) -> None:
    with pytest.raises(DayInUseError):
        await repository.delete_day(day.id)


async def test_creates_updates_and_deletes_hour(
    repository: ScheduleRepository, db_session: AsyncSession, day: Day
) -> None:
    hour = await repository.create_hour(day_id=day.id, start_time=time(12), end_time=time(13))
    async with db_session.begin():
        assert await repository.get_hour(hour.id) == HourDetails(
            id=hour.id, day_id=day.id, start_time=time(12), end_time=time(13)
        )

    updated = await repository.update_hour(
        hour.id, day_id=day.id, start_time=time(13), end_time=time(14)
    )
    assert updated == HourDetails(
        id=hour.id, day_id=day.id, start_time=time(13), end_time=time(14)
    )
    assert await repository.delete_hour(hour.id) == updated
    assert await repository.delete_hour(hour.id) is None
    assert await repository.update_hour(
        hour.id, day_id=day.id, start_time=time(12), end_time=time(13)
    ) is None
    assert await repository.get_hour(hour.id) is None


async def test_rejects_hour_for_unknown_day(repository: ScheduleRepository) -> None:
    with pytest.raises(DayNotFoundError):
        await repository.create_hour(day_id=-1, start_time=time(10), end_time=time(11))


async def test_rejects_duplicate_hour(
    repository: ScheduleRepository, slot: AvailableHours
) -> None:
    with pytest.raises(HourAlreadyExistsError):
        await repository.create_hour(
            day_id=slot.day_id, start_time=slot.start_time, end_time=slot.end_time
        )


async def test_cannot_delete_hour_linked_to_run(
    repository: ScheduleRepository, slot: AvailableHours, booked_run: Run
) -> None:
    with pytest.raises(HourInUseError):
        await repository.delete_hour(slot.id)
