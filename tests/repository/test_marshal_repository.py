import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import DayDetails
from app.consts.exceptions import InvalidMarshallError
from app.db.models import Day, User
from app.repositories.marshal_repository import MarshalRepository

pytestmark = pytest.mark.asyncio


@pytest.fixture
def repository(db_session: AsyncSession) -> MarshalRepository:
    return MarshalRepository(db_session)


async def test_lists_marshal_ids_in_order(
    repository: MarshalRepository, marshal: User, customer: User
) -> None:
    ids = await repository.get_all_marshals()

    assert marshal.id in ids
    assert customer.id not in ids
    assert ids == sorted(ids)


async def test_assignment_and_removal_keep_the_day_date(
    repository: MarshalRepository, day: Day, marshal: User
) -> None:
    assert await repository.set_marshall_on_day(day.id, marshal.id) == DayDetails(
        id=day.id, date=day.date, marshall_id=marshal.id
    )
    assert await repository.set_marshall_on_day(day.id, None) == DayDetails(
        id=day.id, date=day.date, marshall_id=None
    )


async def test_assignment_rejects_a_customer(
    repository: MarshalRepository, day: Day, customer: User
) -> None:
    with pytest.raises(InvalidMarshallError):
        await repository.set_marshall_on_day(day.id, customer.id)


async def test_assignment_returns_none_for_missing_day(
    repository: MarshalRepository, marshal: User
) -> None:
    assert await repository.set_marshall_on_day(-1, marshal.id) is None
