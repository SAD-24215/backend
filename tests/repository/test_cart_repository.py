from datetime import time

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import BookingSlot
from app.consts.exceptions import CartInUseError, CartModelInUseError, CartModelNotFoundError
from app.db.models import AvailableHours, Cart, CartModel, Day, Run
from app.repositories.cart_repository import CartRepository

pytestmark = pytest.mark.asyncio


@pytest.fixture
def repository(db_session: AsyncSession) -> CartRepository:
    return CartRepository(db_session)


async def test_creates_updates_and_deletes_cart_and_model(
    repository: CartRepository, db_session: AsyncSession, cart_model: CartModel
) -> None:
    async with db_session.begin():
        model_id = await repository.add_cart_model(name="Junior", description="Test", price=800)
        assert await repository.update_cart_model(
            model_id, name="Junior Plus", description="Updated", price=900
        )
        model = await db_session.get(CartModel, model_id)
        assert (model.model, model.description, model.price) == ("Junior Plus", "Updated", 900)

        cart_id = await repository.add_cart(cart_model_id=model_id, is_available=True)
        assert await repository.update_cart(
            cart_id, cart_model_id=cart_model.id, is_available=False
        )
        stored_cart = await db_session.get(Cart, cart_id)
        assert stored_cart.cart_model_id == cart_model.id and not stored_cart.is_available

        assert await repository.delete_cart(cart_id)
        assert not await repository.delete_cart(cart_id)
        assert not await repository.update_cart(
            cart_id, cart_model_id=cart_model.id, is_available=True
        )
        assert await repository.delete_cart_model(model_id)
        assert not await repository.delete_cart_model(model_id)
        assert not await repository.update_cart_model(
            model_id, name="Missing", description="", price=900
        )


@pytest.mark.parametrize("operation", ["add", "update"])
async def test_rejects_unknown_cart_model(
    repository: CartRepository, db_session: AsyncSession, cart: Cart, operation: str
) -> None:
    with pytest.raises(CartModelNotFoundError):
        async with db_session.begin():
            if operation == "add":
                await repository.add_cart(cart_model_id=-1, is_available=True)
            else:
                await repository.update_cart(cart.id, cart_model_id=-1, is_available=True)


async def test_cannot_delete_a_model_with_carts(
    repository: CartRepository, db_session: AsyncSession, cart: Cart
) -> None:
    with pytest.raises(CartModelInUseError):
        async with db_session.begin():
            await repository.delete_cart_model(cart.cart_model_id)


async def test_cannot_delete_a_cart_linked_to_run(
    repository: CartRepository, db_session: AsyncSession, cart: Cart, booked_run: Run
) -> None:
    with pytest.raises(CartInUseError):
        async with db_session.begin():
            await repository.delete_cart(cart.id)


async def test_availability_excludes_maintenance_and_overlapping_runs(
    repository: CartRepository,
    db_session: AsyncSession,
    cart_model: CartModel,
    booked_run: Run,
    day: Day,
) -> None:
    async with db_session.begin():
        other_day = Day(date=day.date)
        overlap = AvailableHours(day=other_day, start_time=time(10, 30), end_time=time(11, 30))
        adjacent = AvailableHours(day=other_day, start_time=time(11), end_time=time(12))
        free_cart = Cart(cart_model_id=cart_model.id, is_available=True)
        disabled_cart = Cart(cart_model_id=cart_model.id, is_available=False)
        empty_model = CartModel(model="No carts", description="", price=900)
        db_session.add_all([overlap, adjacent, free_cart, disabled_cart, empty_model])
        await db_session.flush()

        models = await repository.get_available_models(day_id=other_day.id, hour_id=overlap.id)
        by_id = {model.cart_model_id: model.available_count for model in models}
        assert by_id[cart_model.id] == 1
        assert by_id[empty_model.id] == 0
        slot = await repository.get_booking_slot(
            day_id=other_day.id, hour_id=overlap.id, lock=True
        )
        assert slot == BookingSlot(day.date, time(10, 30), time(11, 30))
        assert await repository.lock_available_cart_id(cart_model.id, slot) == free_cart.id
        assert await repository.lock_available_cart_id(empty_model.id, slot) is None

        models = await repository.get_available_models(day_id=other_day.id, hour_id=adjacent.id)
        by_id = {model.cart_model_id: model.available_count for model in models}
        assert by_id[cart_model.id] == 2
        assert await repository.get_booking_slot(day_id=day.id, hour_id=overlap.id) is None
        assert await repository.get_available_models(day_id=day.id, hour_id=overlap.id) is None
