import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import CartCenterInfo, CartModelInfo
from app.db.models import Cart, CartCenterData, CartModel
from app.repositories.info_repository import InfoRepository
from app.services.info_service import InfoService

pytestmark = pytest.mark.asyncio


@pytest.fixture
def info_service(db_session: AsyncSession) -> InfoService:
    return InfoService(InfoRepository(db_session))


async def test_updates_and_reads_center_information(
    info_service: InfoService, db_session: AsyncSession
) -> None:
    async with db_session.begin():
        await db_session.execute(delete(CartCenterData))
        db_session.add(CartCenterData(address="Initial address", rules="Initial rules"))

    expected = CartCenterInfo("New address", "New rules")
    assert await info_service.update_info(address=expected.address, rules=expected.rules) == expected
    assert await info_service.get_info() == expected


async def test_returns_none_without_center_information(
    info_service: InfoService, db_session: AsyncSession
) -> None:
    async with db_session.begin():
        await db_session.execute(delete(CartCenterData))

    assert await info_service.update_info(address="Address", rules="Rules") is None
    assert await info_service.get_info() is None


async def test_returns_price_list_item_as_dto(
    info_service: InfoService, cart_model: CartModel, cart: Cart
) -> None:
    result = await info_service.get_cart_models()

    assert CartModelInfo(
        cart_model_id=cart_model.id,
        name=cart_model.model,
        description=cart_model.description,
        price=cart_model.price,
        cart_count=1,
    ) in result
