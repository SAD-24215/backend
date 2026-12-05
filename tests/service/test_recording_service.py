import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.exceptions import RecordingConflictError
from app.db.models import AvailableHours, Cart, CartModel, User
from app.repositories.recording_repository import RecordingRepository
from app.services.recording_service import RecordingService

pytestmark = pytest.mark.asyncio


@pytest.fixture
def recording_service(db_session: AsyncSession) -> RecordingService:
    return RecordingService(RecordingRepository(db_session))


async def test_cancellation_allows_booking_the_same_cart_again(
    recording_service: RecordingService,
    customer: User,
    slot: AvailableHours,
    cart_model: CartModel,
    cart: Cart,
) -> None:
    user_id = customer.id
    request = dict(
        user_id=user_id, hour_id=slot.id, day_id=slot.day_id, cart_model_id=cart_model.id
    )
    run = await recording_service.record(**request)
    assert run is not None and run.total_price == cart_model.price

    with pytest.raises(RecordingConflictError):
        await recording_service.record(**request)

    cancelled = await recording_service.unrecord(run_id=run.id, user_id=user_id)
    assert cancelled is not None and cancelled.is_cancelled
    new_run = await recording_service.record(**request)
    assert new_run is not None and new_run.id != run.id and not new_run.is_cancelled


async def test_returns_none_when_the_hour_does_not_belong_to_the_day(
    recording_service: RecordingService,
    customer: User,
    slot: AvailableHours,
    cart: Cart,
) -> None:
    result = await recording_service.record(
        user_id=customer.id, hour_id=slot.id, day_id=-1, cart_model_id=cart.cart_model_id
    )

    assert result is None


async def test_returns_none_when_cancelling_unknown_run(
    recording_service: RecordingService, customer: User
) -> None:
    assert await recording_service.unrecord(run_id=-1, user_id=customer.id) is None
