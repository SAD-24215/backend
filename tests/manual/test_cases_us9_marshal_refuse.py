"""
QA test cases — US 9. Отказ маршала от заезда
Задача 9.3: отказ, обновление статуса у клиента, запрет для чужих смен
Исполнитель: Новиков Д.А. | Итерация 3
Статус: Заблокировано (нет endpoint отказа маршала)
Модель: Run.is_cancelled уже есть.
"""

import pytest


@pytest.mark.skip(reason="API отказа маршала отсутствует")
def test_marshal_refuse_own_run():
    """9.1 Отказ от заезда своей смены → is_cancelled=True."""
    raise NotImplementedError("Нужен PATCH/POST отказа + проверка Run.is_cancelled")


@pytest.mark.skip(reason="API отказа маршала отсутствует")
def test_customer_sees_cancelled_status():
    """9.2 Клиент видит обновлённый статус отказа."""
    raise NotImplementedError


@pytest.mark.skip(reason="API отказа маршала отсутствует")
def test_marshal_cannot_refuse_foreign_shift():
    """9.3 Отказ чужой смены → 403."""
    raise NotImplementedError
