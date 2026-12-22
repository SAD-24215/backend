"""
QA test cases — US 12. Создание брони администратором
Задача 12.3: ручная бронь, конфликт доступности, права администратора
Исполнитель: Новиков Д.А. | Итерация 3
Статус: Заблокировано (нет admin endpoint создания брони)
"""

import pytest


@pytest.mark.skip(reason="Admin API создания брони отсутствует")
def test_admin_creates_booking_free_slot():
    """12.1 Бронь на свободный слот → создана."""
    raise NotImplementedError


@pytest.mark.skip(reason="Admin API создания брони отсутствует")
def test_admin_assigns_multiple_carts():
    """12.2 Несколько доступных картов → все назначены."""
    raise NotImplementedError


@pytest.mark.skip(reason="Admin API создания брони отсутствует")
def test_admin_booking_conflict_rejected():
    """12.3 Конфликт доступности → операция отклонена."""
    raise NotImplementedError


@pytest.mark.skip(reason="Admin API создания брони отсутствует")
def test_admin_cannot_double_assign_cart():
    """12.4 Уже назначенный карт → повтор запрещён."""
    raise NotImplementedError


@pytest.mark.skip(reason="Admin API создания брони отсутствует")
def test_marshal_or_customer_cannot_create_admin_booking():
    """12.5 Маршал/клиент → доступ запрещён."""
    raise NotImplementedError
