"""
QA test cases — US 10. Расписание и брони для администратора
Задача 10.3: полнота списка, статусы, доступ только администратора
Исполнитель: Новиков Д.А. | Итерация 3
Статус: Заблокировано (нет admin endpoint расписания)
"""

import pytest


@pytest.mark.skip(reason="Admin API расписания отсутствует")
def test_admin_sees_full_schedule_and_bookings():
    """10.1 Полное расписание и брони, корректные статусы."""
    raise NotImplementedError


@pytest.mark.skip(reason="Admin API расписания отсутствует")
def test_admin_booking_statuses_match_data():
    """10.2 Статусы броней соответствуют данным."""
    raise NotImplementedError


@pytest.mark.skip(reason="Admin API расписания отсутствует")
def test_non_admin_cannot_access_schedule():
    """10.3 Не-админ → 403."""
    raise NotImplementedError
