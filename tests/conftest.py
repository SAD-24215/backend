"""Подключение к тестовой PostgreSQL и изоляция данных каждого теста."""

from collections.abc import AsyncIterator
from datetime import date, time, timedelta
from uuid import uuid4

import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.core.config import settings
from app.db.models import AvailableHours, Cart, CartModel, Day, Role, Run, RunCart, User


@pytest_asyncio.fixture(loop_scope="function")
async def db_engine() -> AsyncIterator[AsyncEngine]:
    """Создаёт engine исключительно из настроек TEST_DB_*."""
    engine = create_async_engine(settings.test_sqlalchemy_database_uri)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Откатывает данные теста, включая commit внутри репозитория."""
    async with db_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            async with AsyncSession(
                bind=connection,
                join_transaction_mode="create_savepoint",
                expire_on_commit=False,
            ) as session:
                yield session
        finally:
            await transaction.rollback()


async def _create_user(db_session: AsyncSession, role_name: str) -> User:
    async with db_session.begin():
        role_id = await db_session.scalar(select(Role.id).where(Role.name == role_name))
        assert role_id is not None
        user = User(role_id=role_id, system_id=str(uuid4()))
        db_session.add(user)
        await db_session.flush()
    return user


@pytest_asyncio.fixture
async def customer(db_session: AsyncSession) -> User:
    return await _create_user(db_session, "customer")


@pytest_asyncio.fixture
async def marshal(db_session: AsyncSession) -> User:
    return await _create_user(db_session, "marshal")


@pytest_asyncio.fixture
async def work_date(db_session: AsyncSession) -> date:
    """Выбирает понедельник вне существующего расписания."""
    async with db_session.begin():
        last_day = await db_session.scalar(select(func.max(Day.date)))
    base_date = date(2040, 12, 30)
    if last_day is not None:
        base_date = max(last_day, base_date)
    return base_date + timedelta(days=7 - base_date.weekday())


@pytest_asyncio.fixture
async def day(db_session: AsyncSession, work_date: date) -> Day:
    async with db_session.begin():
        day = Day(date=work_date)
        db_session.add(day)
        await db_session.flush()
    return day


@pytest_asyncio.fixture
async def slot(db_session: AsyncSession, day: Day) -> AvailableHours:
    async with db_session.begin():
        slot = AvailableHours(day_id=day.id, start_time=time(10), end_time=time(11))
        db_session.add(slot)
        await db_session.flush()
    return slot


@pytest_asyncio.fixture
async def cart_model(db_session: AsyncSession) -> CartModel:
    async with db_session.begin():
        model = CartModel(model="Test Sport", description="Test cart", price=1200)
        db_session.add(model)
        await db_session.flush()
    return model


@pytest_asyncio.fixture
async def cart(db_session: AsyncSession, cart_model: CartModel) -> Cart:
    async with db_session.begin():
        cart = Cart(cart_model_id=cart_model.id, is_available=True)
        db_session.add(cart)
        await db_session.flush()
    return cart


@pytest_asyncio.fixture
async def booked_run(
    db_session: AsyncSession, customer: User, slot: AvailableHours, cart: Cart
) -> Run:
    async with db_session.begin():
        run = Run(
            customer_id=customer.id,
            available_hours_id=slot.id,
            run_carts=[RunCart(cart_id=cart.id)],
        )
        db_session.add(run)
        await db_session.flush()
    return run
