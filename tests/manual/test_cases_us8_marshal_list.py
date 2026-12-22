"""
QA test cases — US 8. Список записанных клиентов для маршала
Задача 8.3: список, пустой заезд, запрет просмотра чужой смены
Исполнитель: Новиков Д.А. | Итерация 3
Статус: Заблокировано (нет endpoint списка клиентов маршала)
"""

import pytest


@pytest.mark.skip(reason="API списка клиентов маршала отсутствует")
def test_marshal_sees_own_shift_clients():
    """8.1 Список клиентов своей смены → полный список."""
    raise NotImplementedError("Нужен GET /marshal/runs или аналог + Day.marshall_id")


@pytest.mark.skip(reason="API списка клиентов маршала отсутствует")
def test_marshal_empty_run_list():
    """8.2 Пустой заезд → пустой список / сообщение."""
    raise NotImplementedError


@pytest.mark.skip(reason="API списка клиентов маршала отсутствует")
def test_marshal_cannot_view_foreign_shift():
    """8.3 Чужой смены → доступ запрещён (403)."""
    raise NotImplementedError
