API расписания
==============

Текущая неделя
--------------

``GET /api/v1/shedule/week`` доступен без токена и возвращает записи
расписания с понедельника по воскресенье по локальной дате сервера.
В каждом элементе ``days`` есть ``id``, ``date``, ``marshal_id`` и ``hours``.
Каждый интервал содержит ``id``, ``start_time`` и ``end_time``.
Для дня без интервалов возвращается ``hours: []``, для недели без рабочих
дней — ``days: []``.

Управление расписанием
----------------------

Маршруты ``/api/v1/shedule/days`` и ``/api/v1/shedule/hours`` доступны
пользователю с ролью ``admin`` и принимают
``Authorization: Bearer <access_token>``.

* Для дней ``GET`` и ``DELETE`` принимают ``day_id`` в query.
  ``POST`` принимает ``date`` и необязательный ``marshall_id``.
  ``PUT`` принимает ``id``, ``date`` и ``marshall_id`` в теле.
  Значение ``null`` снимает назначение маршала.
* Для интервалов ``GET`` и ``DELETE`` принимают ``hour_id`` в query.
  ``POST`` принимает ``day_id``, ``start_time`` и ``end_time``, а ``PUT`` —
  те же поля и ``id``. Время передаётся без часового пояса,
  окончание должно быть позже начала.

Создание возвращает ``201``. Чтение, обновление и удаление возвращают
``200`` с полями записи. Отсутствующая запись даёт ``404``, конфликт
уникальности или удаление связанной записи — ``409``.

Эндпоинты
---------

.. automodule:: app.features.schedule.route
   :members: get_week, get_day, add_day, update_day, delete_day, get_hour, create_hour, update_hour, delete_hour
   :member-order: bysource

Схемы запросов и ответов
------------------------

.. automodule:: app.features.schedule.schemas
   :members:
   :member-order: bysource
