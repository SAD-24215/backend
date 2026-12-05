API маршалов
============

``GET /api/v1/marshals`` доступен без токена и возвращает список
объектов с полем ``id``. Если маршалов нет, ответ содержит пустой список.

Назначать и снимать маршала могут пользователи с ролью ``admin`` или
``marshal``. Эти маршруты принимают ``Authorization: Bearer <access_token>``.

* ``POST /api/v1/marshals/day`` принимает ``day_id`` и ``marshall_id`` в теле.
  Ответ ``201`` содержит обновлённый день.
* ``DELETE /api/v1/marshals/day?day_id=7`` возвращает ``200`` и день
  с ``marshall_id: null``.

Если день отсутствует, ответ ``404``. При попытке назначить пользователя
без роли ``marshal`` ответ ``422``. Если у маршала уже есть другая запись на
эту дату, ответ ``409``.

Эндпоинты
---------

.. automodule:: app.features.marshal.route
   :members: get_all_marshals, set_marshall_on_day, remove_marshall_from_day
   :member-order: bysource

Схемы запросов и ответов
------------------------

.. automodule:: app.features.marshal.schemas
   :members:
   :member-order: bysource
