import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.exceptions import RecordingConflictError
from app.db.models import AvailableHours, Cart, CartModel, Run, RunCart, User
from app.repositories.recording_repository import RecordingRepository

pytestmark = pytest.mark.asyncio


@pytest.fixture
def repository(db_session: AsyncSession) -> RecordingRepository:
    return RecordingRepository(db_session)


async def test_booking_links_only_a_free_cart_of_the_selected_model(
    repository: RecordingRepository,
    db_session: AsyncSession,
    booked_run: Run,
    cart_model: CartModel,
    customer: User,
    slot: AvailableHours,
) -> None:
    async with db_session.begin():
        disabled = Cart(cart_model_id=cart_model.id, is_available=False)
        free = Cart(cart_model_id=cart_model.id, is_available=True)
        db_session.add_all([disabled, free])
        await db_session.flush()

    result = await repository.record(
        user_id=customer.id, hour_id=slot.id, day_id=slot.day_id, cart_model_id=cart_model.id
    )

    assert result is not None
    assert result.customer_id == customer.id
    assert result.available_hours_id == slot.id
    assert result.total_price == cart_model.price
    assert not result.is_cancelled
    cart_id = await db_session.scalar(select(RunCart.cart_id).where(RunCart.run_id == result.id))
    assert cart_id == free.id


async def test_booking_rejects_model_without_free_carts(
    repository: RecordingRepository,
    booked_run: Run,
    cart: Cart,
    customer: User,
    slot: AvailableHours,
) -> None:
    with pytest.raises(RecordingConflictError):
        await repository.record(
            user_id=customer.id, hour_id=slot.id, day_id=slot.day_id, cart_model_id=cart.cart_model_id
        )


@pytest.mark.parametrize("missing_field", ["user_id", "hour_id", "day_id", "cart_model_id"])
async def test_booking_returns_none_if_required_record_is_missing(
    repository: RecordingRepository,
    cart: Cart,
    customer: User,
    slot: AvailableHours,
    missing_field: str,
) -> None:
    payload = dict(
        user_id=customer.id, hour_id=slot.id, day_id=slot.day_id, cart_model_id=cart.cart_model_id
    )
    payload[missing_field] = -1

    assert await repository.record(**payload) is None


async def test_cancellation_clears_only_the_matching_users_cart_links(
    repository: RecordingRepository,
    db_session: AsyncSession,
    booked_run: Run,
    cart: Cart,
) -> None:
    async with db_session.begin():
        other_cart = Cart(cart_model_id=cart.cart_model_id)
        other_run = Run(
            customer_id=booked_run.customer_id,
            available_hours_id=booked_run.available_hours_id,
            run_carts=[RunCart(cart=other_cart)],
        )
        db_session.add(other_run)
        await db_session.flush()

    run_id = booked_run.id
    user_id = booked_run.customer_id
    assert await repository.unrecord(run_id=run_id, user_id=-1) is None
    async with db_session.begin():
        assert await db_session.scalar(select(RunCart.id).where(RunCart.run_id == run_id))
        await db_session.refresh(booked_run)
        assert not booked_run.is_cancelled

    cancelled = await repository.unrecord(run_id=run_id, user_id=user_id)
    assert cancelled is not None and cancelled.is_cancelled
    assert await repository.unrecord(run_id=run_id, user_id=user_id) == cancelled
    assert await db_session.scalar(select(RunCart.id).where(RunCart.run_id == run_id)) is None
    assert await db_session.scalar(select(RunCart.id).where(RunCart.run_id == other_run.id))
    await db_session.refresh(booked_run)
    assert booked_run.is_cancelled
