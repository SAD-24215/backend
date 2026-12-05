import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import AvailableCartModel
from app.consts.exceptions import CartModelNotFoundError
from app.db.models import AvailableHours, Cart, CartModel
from app.repositories.cart_repository import CartRepository
from app.services.cart_service import CartService

pytestmark = pytest.mark.asyncio


@pytest.fixture
def cart_service(db_session: AsyncSession) -> CartService:
    return CartService(CartRepository(db_session))


async def test_manages_cart_and_model(
    cart_service: CartService, db_session: AsyncSession
) -> None:
    async with db_session.begin():
        model_id = await cart_service.add_cart_model(name="Sport", description="Test", price=900)
        assert await cart_service.update_cart_model(
            model_id, name="Sport Plus", description="Updated", price=1200
        )
        cart_id = await cart_service.add_cart(cart_model_id=model_id, is_available=True)
        assert await cart_service.update_cart(cart_id, cart_model_id=model_id, is_available=False)
        stored_cart = await db_session.get(Cart, cart_id)
        assert stored_cart.cart_model_id == model_id and not stored_cart.is_available
        assert await cart_service.delete_cart(cart_id)
        assert await cart_service.delete_cart_model(model_id)


async def test_returns_available_models_for_requested_slot(
    cart_service: CartService,
    db_session: AsyncSession,
    slot: AvailableHours,
    cart: Cart,
    cart_model: CartModel,
) -> None:
    async with db_session.begin():
        models = await cart_service.get_available_models(day_id=slot.day_id, hour_id=slot.id)
        assert AvailableCartModel(cart_model.id, cart_model.model, 1) in models

        assert await cart_service.update_cart(
            cart.id, cart_model_id=cart_model.id, is_available=False
        )
        models = await cart_service.get_available_models(day_id=slot.day_id, hour_id=slot.id)
        assert AvailableCartModel(cart_model.id, cart_model.model, 0) in models

    assert await cart_service.get_available_models(day_id=-1, hour_id=slot.id) is None


async def test_rejects_creating_cart_for_missing_model(
    cart_service: CartService, db_session: AsyncSession
) -> None:
    with pytest.raises(CartModelNotFoundError):
        async with db_session.begin():
            await cart_service.add_cart(cart_model_id=-1, is_available=True)
