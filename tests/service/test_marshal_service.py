import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import DayDetails
from app.consts.exceptions import InvalidMarshallError
from app.db.models import Day, User
from app.repositories.marshal_repository import MarshalRepository
from app.services.marshal_service import MarshalService

pytestmark = pytest.mark.asyncio


@pytest.fixture
def marshal_service(db_session: AsyncSession) -> MarshalService:
    return MarshalService(MarshalRepository(db_session))


async def test_returns_only_marshals(
    marshal_service: MarshalService, marshal: User, customer: User
) -> None:
    ids = await marshal_service.get_all_marshals()

    assert marshal.id in ids
    assert customer.id not in ids


async def test_assigns_and_removes_marshal_from_day(
    marshal_service: MarshalService, day: Day, marshal: User
) -> None:
    assert await marshal_service.set_marshall_on_day(day.id, marshal.id) == DayDetails(
        id=day.id, date=day.date, marshall_id=marshal.id
    )
    assert await marshal_service.remove_marshall_from_day(day.id) == DayDetails(
        id=day.id, date=day.date, marshall_id=None
    )


async def test_rejects_customer_assignment(
    marshal_service: MarshalService, day: Day, customer: User
) -> None:
    with pytest.raises(InvalidMarshallError):
        await marshal_service.set_marshall_on_day(day.id, customer.id)


async def test_removal_returns_none_for_missing_day(marshal_service: MarshalService) -> None:
    assert await marshal_service.remove_marshall_from_day(-1) is None
