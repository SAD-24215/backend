"""
QA manual / future API test cases — US 1. Бронирование слота клиентом
Задача 1.5: проверить один и несколько картов, нехватку и одновременные запросы
Исполнитель: Новиков Д.А. | Итерация 3

Статус на момент итерации: Заблокировано (нет endpoint создания брони клиентом).
После появления API — раскомментировать/дописать вызовы и прогнать.
"""

import pytest

# Ожидаемые идентификаторы сценариев из qa_checklist.rst
CASE_1_1 = "1.1"  # один свободный карт
CASE_1_2 = "1.2"  # несколько свободных картов
CASE_1_3 = "1.3"  # больше картов, чем доступно
CASE_1_4 = "1.4"  # два одновременных запроса на последний карт
CASE_1_5 = "1.5"  # повторное назначение одного карта


@pytest.mark.skip(reason="API бронирования клиентом отсутствует в backend (итерация 3)")
def test_book_single_free_cart():
    """1.1 Забронировать один свободный карт → бронь создана, карт назначен."""
    # client = authenticated_client(role="customer")
    # slot_id, cart_id = prepare_free_slot_and_cart()
    # response = client.post("/api/runs", json={"available_hours_id": slot_id, "cart_ids": [cart_id]})
    # assert response.status_code == 201
    # assert response.json()["run_carts"][0]["cart_id"] == cart_id
    raise NotImplementedError("Нужен endpoint POST /runs (или аналог)")


@pytest.mark.skip(reason="API бронирования клиентом отсутствует в backend (итерация 3)")
def test_book_multiple_free_carts():
    """1.2 Забронировать несколько свободных картов → все назначены."""
    raise NotImplementedError("Нужен endpoint POST /runs с несколькими cart_ids")


@pytest.mark.skip(reason="API бронирования клиентом отсутствует в backend (итерация 3)")
def test_book_more_carts_than_available():
    """1.3 Запросить больше картов, чем доступно → бронь отклонена, данные целы."""
    raise NotImplementedError("Нужен endpoint + проверка 4xx и отсутствия частичных записей")


@pytest.mark.skip(reason="API бронирования клиентом отсутствует в backend (итерация 3)")
def test_concurrent_last_cart():
    """1.4 Два одновременных запроса на последний карт → только один успешен."""
    # Использовать asyncio.gather / threading для параллельных POST
    raise NotImplementedError("Нужен endpoint + concurrent-тест")


@pytest.mark.skip(reason="API бронирования клиентом отсутствует в backend (итерация 3)")
def test_no_double_assignment_same_cart():
    """1.5 Повторное назначение одного карта → конфликт не допускается."""
    # UniqueConstraint run_id+cart_id в RunCart — ожидаем отказ на уровне API/БД
    raise NotImplementedError("Нужен endpoint + проверка unique/conflict")
