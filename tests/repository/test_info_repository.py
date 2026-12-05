import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import CartCenterInfo
from app.db.models import Cart, CartCenterData, CartModel
from app.repositories.info_repository import InfoRepository

pytestmark = pytest.mark.asyncio


@pytest.fixture
def repository(db_session: AsyncSession) -> InfoRepository:
    return InfoRepository(db_session)


async def test_reads_and_updates_first_center_record(
    repository: InfoRepository, db_session: AsyncSession
) -> None:
    async with db_session.begin():
        await db_session.execute(delete(CartCenterData))
        first = CartCenterData(address="First address", rules="First rules")
        second = CartCenterData(address="Second address", rules="Second rules")
        db_session.add_all([first, second])
        await db_session.flush()
        assert await repository.get_info() == CartCenterInfo(first.address, first.rules)

    expected = CartCenterInfo("New address", "New rules")
    assert await repository.update_info(address=expected.address, rules=expected.rules) == expected

    assert await repository.get_info() == expected
    await db_session.refresh(second)
    assert (second.address, second.rules) == ("Second address", "Second rules")


async def test_returns_none_when_center_record_is_missing(
    repository: InfoRepository, db_session: AsyncSession
) -> None:
    async with db_session.begin():
        await db_session.execute(delete(CartCenterData))

    assert await repository.update_info(address="Address", rules="Rules") is None
    assert await repository.get_info() is None


async def test_price_list_counts_unavailable_carts_and_keeps_empty_models(
    repository: InfoRepository, db_session: AsyncSession, cart: Cart, cart_model: CartModel
) -> None:
    async with db_session.begin():
        empty = CartModel(model="Empty model", description="", price=800)
        disabled = Cart(cart_model_id=cart.cart_model_id, is_available=False)
        db_session.add_all([empty, disabled])
        await db_session.flush()

    models = await repository.get_cart_models()
    by_id = {model.cart_model_id: model for model in models}
    assert by_id[cart_model.id].cart_count == 2
    assert by_id[cart_model.id].price == cart_model.price
    assert by_id[empty.id].cart_count == 0
    assert list(by_id) == sorted(by_id)
