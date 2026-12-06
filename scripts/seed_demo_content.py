"""Populate the demo center and price list in a local test database."""

import argparse
import asyncio
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
MIGRATION_CENTER = ("Большая Садовая улица, 5 корпус 1, Москва", "Не сорить")
DEMO_CENTER = (
    "Демо-адрес: учебный картодром, макет А",
    "Демо-режим работы: ежедневно с 10:00 до 22:00.\n\n"
    "О центре: учебный картодром с заездами для начинающих и опытных пилотов. "
    "Адрес, режим работы и тарифы приведены для демонстрации.\n\n"
    "Правила: пройдите инструктаж, наденьте шлем и выполняйте указания маршала. "
    "Во время заезда соблюдайте дистанцию и возвращайтесь в боксы по сигналу.",
)


@dataclass(frozen=True)
class DemoModel:
    name: str
    price: int
    description: str
    cart_count: int
    unavailable_count: int = 0


MODELS = (
    DemoModel("Junior", 700, "Демо-тариф для знакомства с картингом.", 4),
    DemoModel("Sport", 1000, "Демо-тариф для пилотов с опытом заездов.", 4),
    DemoModel("Pro", 1400, "Демо-тариф для опытных пилотов.", 2, unavailable_count=1),
)


class ContentError(Exception):
    """Conflict described by the seed without database exception details."""


async def prepare_center(session: "AsyncSession", init_center: bool) -> str:
    from sqlalchemy import select

    from app.db.models import CartCenterData

    center = await session.scalar(
        select(CartCenterData).order_by(CartCenterData.id).limit(1).with_for_update()
    )
    if center is None:
        raise ContentError("запись центра отсутствует. Проверьте штатные миграции.")
    current = (center.address, center.rules)
    if init_center and current == MIGRATION_CENTER:
        center.address, center.rules = DEMO_CENTER
        return "Заполнено: адрес и правила центра."
    if current == MIGRATION_CENTER:
        return "Пропуск: исходная запись центра. Для первого заполнения добавьте --init-center."
    return "Пропуск: существующий адрес и правила сохранены."


async def prepare_model(session: "AsyncSession", demo: DemoModel) -> str:
    from sqlalchemy import select

    from app.db.models import Cart, CartModel

    matches = (
        await session.scalars(select(CartModel).where(CartModel.model == demo.name).limit(2))
    ).all()
    if len(matches) > 1:
        raise ContentError(f"найдено несколько моделей {demo.name}. Изменения отменены.")
    if matches:
        available = (
            await session.scalars(select(Cart.is_available).where(Cart.cart_model_id == matches[0].id))
        ).all()
        actual = (len(available), available.count(False))
        expected = (demo.cart_count, demo.unavailable_count)
        if actual != expected:
            return (
                f"Расхождение: {demo.name}, картов {actual[0]}, недоступных {actual[1]}. "
                f"Для демо ожидалось {expected[0]} и {expected[1]}. Текущий состав сохранён."
            )
        return f"Пропуск: {demo.name}, модель и карты сохранены."

    session.add(
        CartModel(
            model=demo.name,
            price=demo.price,
            description=demo.description,
            carts=[
                Cart(is_available=index >= demo.unavailable_count)
                for index in range(demo.cart_count)
            ],
        )
    )
    return (
        f"Создано: {demo.name}, цена {demo.price}, картов {demo.cart_count}, "
        f"недоступных {demo.unavailable_count}."
    )


async def seed_content(init_center: bool) -> int:
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.core.config import settings

    if (settings.test_db_address or "").lower() not in LOCAL_HOSTS:
        print("Ошибка: TEST_DB_ADDRESS должен указывать на локальную машину.", file=sys.stderr)
        return 1

    engine = create_async_engine(settings.test_sqlalchemy_database_uri, hide_parameters=True)
    sessions = async_sessionmaker(engine)
    try:
        async with sessions.begin() as session:
            messages = [await prepare_center(session, init_center)]
            for demo in MODELS:
                messages.append(await prepare_model(session, demo))
        for message in messages:
            print(message)
        return 0
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, choices=["test"], help="Локальная тестовая БД.")
    parser.add_argument(
        "--init-center",
        action="store_true",
        help="Заполнить адрес и правила, если запись совпадает со значениями из миграции.",
    )
    args = parser.parse_args()
    print("Цель: db=test.")
    try:
        return asyncio.run(seed_content(args.init_center))
    except ContentError as error:
        print(f"Ошибка контента: {error}", file=sys.stderr)
    except KeyboardInterrupt:
        print("Заполнение прервано.", file=sys.stderr)
    except Exception as error:
        # Connection and validation exceptions can contain credentials.
        print(
            f"Ошибка заполнения контента ({type(error).__name__}). "
            "Проверьте зависимости, настройки TEST_DB_*, подключение и миграции.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
