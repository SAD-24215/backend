def test_slots(call, record, edit_day, initial_hour, booked_hour):
    endpoint = "shedule/hours"
    admin = "Администратор"
    readers = "Перечитать неделю клиентом и маршалом."
    base = {initial_hour: "10:00–11:00"}
    free, overlap, adjacent, moved = "12:00–13:00", "10:30–11:30", "11:00–12:00", "13:00–14:00"
    day = f"День {edit_day}, слот {initial_hour} 10:00–11:00."
    owned = set()

    def item(key):
        return f"{endpoint}?hour_id={key}"

    def times(hour):
        return hour["start_time"][:5] + "–" + hour["end_time"][:5]

    def body(interval, key=None):
        start, end = interval.split("–")
        payload = dict(day_id=edit_day, start_time=start, end_time=end)
        if key is not None:
            payload["id"] = key
        return payload

    def read(role):
        code, result = call("GET", "shedule/week", role)
        if code != 200:
            return f"HTTP {code}"
        found = [d for d in result["days"] if d["id"] == edit_day]
        if len(found) != 1:
            return f"Число дней с ID {edit_day} — {len(found)}"
        hours = found[0]["hours"]
        keys = {h["id"]: times(h) for h in hours}
        return keys if len(keys) == len(hours) else "Дубли ID"

    def views():
        return [read("customer"), read("marshal")]

    def summary(pair):
        return (
            f"Обе роли {pair[0]}" if pair[0] == pair[1] else f"Клиент {pair[0]}, маршал {pair[1]}"
        )

    def post(interval, role="admin"):
        code, result = call("POST", endpoint, role, body(interval))
        key = result.get("id") if code == 201 else None
        if key and key not in (initial_hour, booked_hour) and result.get("day_id") == edit_day:
            owned.add(key)
            return code, key
        return code, None

    def cleanup(key):
        if key in owned:
            code, _ = call("DELETE", item(key), "admin")
            if code in (200, 404):
                owned.remove(key)
                return code
            raise RuntimeError(f"Не удалось убрать пробный слот {key}, HTTP {code}")

    def check(number, data, steps, expected, actual, ok, role=admin):
        record(f"S2-{number:02d}", "S2 S3 №11", role, data, steps, expected, actual, bool(ok))

    before = views()
    check(
        1,
        day,
        readers + " Сверить ID и границы, найти свободное окно и пересечение.",
        "Единственный слот 10:00–11:00. Свободно 12:00–13:00, проба 10:30–11:30 пересекает слот.",
        summary(before),
        before == [base, base],
        "Клиент, маршал",
    )
    if before != [base, base]:
        raise RuntimeError("Нарушена исходная конфигурация дня. Запись остановлена.")

    try:
        code, key = post(free)
        pair = views()
        current = {**base, key: free}
        check(
            2,
            day,
            f"POST {free}. " + readers,
            "201. Один новый ID, обе роли видят оба слота.",
            f"POST {code}, ID {key}. " + summary(pair),
            code == 201 and key and pair == [current] * 2,
        )
        if not key:
            raise RuntimeError("Нет ID пробного интервала для редактирования")
        data = day + f" Пробный {key} {free}."

        for n, interval, expected in (
            (3, base[initial_hour], "Точный дубликат отклонён с 409. Список прежний."),
            (
                4,
                overlap,
                "По рабочему критерию S3 пересечение отклонено с 409 или 422. Список прежний.",
            ),
            (
                5,
                adjacent,
                "Смежный интервал принят с 201. Видны три слота. После очистки снова два.",
            ),
        ):
            code, extra = post(interval)
            pair = views()
            wanted = {**current, extra: interval} if n == 5 else current
            ok = (code == 201 and extra) if n == 5 else code in ((409,) if n == 3 else (409, 422))
            fact = f"POST {code}. " + summary(pair)
            if extra:
                status = cleanup(extra)
                restored = views()
                fact += f". DELETE {status}, восстановлено {restored == [current] * 2}."
                ok = ok and status == 200 and restored == [current] * 2
            check(
                n,
                data,
                f"POST {interval}. " + readers + " Удалить только созданную пробу.",
                expected,
                fact,
                ok and pair == [wanted] * 2,
            )

        code, _ = call("PUT", endpoint, "admin", body(overlap, key))
        pair = views()
        fact = f"PUT {code}. " + summary(pair)
        if code == 200 or pair != [current] * 2:
            status, _ = call("PUT", endpoint, "admin", body(free, key))
            restored = views()
            fact += f". Возврат PUT {status}, восстановлено {restored == [current] * 2}."
        check(
            6,
            data,
            f"PUT {key} на {overlap}. " + readers + f" При изменении вернуть {free}.",
            "По рабочему критерию S3 пересечение отклонено с 409 или 422. Слоты прежние.",
            fact,
            code in (409, 422) and pair == [current] * 2,
        )

        code, extra = post("14:00–14:00")
        pair = views()
        cleanup(extra)
        status, _ = call("PUT", endpoint, "admin", body("15:00–14:00", key))
        after = views()
        if status == 200:
            call("PUT", endpoint, "admin", body(free, key))
        check(
            7,
            data,
            "POST 14:00–14:00 и PUT 15:00–14:00. После каждого запроса " + readers.lower(),
            "Оба ответа 422. Данные не изменились.",
            f"POST {code}, {summary(pair)}. PUT {status}, {summary(after)}.",
            code == status == 422 and pair == after == [current] * 2,
        )

        for n, role, label in (
            (8, "customer", "Клиент"),
            (9, "marshal", "Маршал"),
            (10, None, "Без входа"),
        ):
            denied = 401 if role is None else 403
            create, extra = post("15:00–16:00", role)
            snapshots = [views()]
            cleanup(extra)
            update, _ = call("PUT", endpoint, role, body(moved, key))
            snapshots.append(views())
            if update == 200:
                call("PUT", endpoint, "admin", body(free, key))
            delete, _ = call("DELETE", item(key), role)
            snapshots.append(views())
            statuses = [create, update, delete]
            stable = all(pair == [current] * 2 for pair in snapshots)
            check(
                n,
                data,
                f"POST 15:00–16:00, PUT {key} на {moved}, DELETE {key}. После каждой операции "
                + readers.lower(),
                f"Три отказа {denied}. В обеих выдачах два неизменённых слота.",
                f"POST, PUT, DELETE {statuses}. Совпадение всех повторных чтений — {stable}.",
                statuses == [denied] * 3 and stable,
                label,
            )
            if delete == 200:
                owned.remove(key)
                raise RuntimeError(
                    "Роль удалила пробный интервал. Изменение по этому ID невозможно."
                )

        code, _ = call("PUT", endpoint, "admin", body(moved, key))
        pair = views()
        check(
            11,
            data,
            f"PUT {key} на {moved}. " + readers,
            "200. В обоих представлениях прежний ID с новым временем, без дубля.",
            f"PUT {code}. " + summary(pair),
            code == 200 and pair == [{**base, key: moved}] * 2,
        )
        code = cleanup(key)
        status, _ = call("GET", item(key), "admin")
        pair = views()
        check(
            12,
            day + f" Проба {key} {moved}.",
            f"DELETE {key}, GET по ID. " + readers,
            "DELETE 200, GET 404. Остался только исходный интервал.",
            f"DELETE {code}, GET {status}. " + summary(pair),
            code == 200 and status == 404 and pair == [base] * 2,
        )
    finally:
        for remaining in tuple(owned):
            cleanup(remaining)

    old_code, old = call("GET", item(booked_hour), "admin")
    if old_code != 200 or old["day_id"] == edit_day or old["id"] != booked_hour:
        raise RuntimeError("Не подтверждён выделенный интервал с записью")
    code, _ = call("DELETE", item(booked_hour), "admin")
    status, new = call("GET", item(booked_hour), "admin")
    check(
        13,
        f"Отдельный день {old['day_id']}, интервал {booked_hour} {times(old)} с тестовой записью.",
        "Прочитать интервал по ID, попытаться удалить и повторить GET.",
        "По контракту DELETE 409, повторный GET 200 с теми же данными.",
        f"GET {old_code}, DELETE {code}, GET {status}. Совпадение — {old == new}.",
        code == 409 and status == 200 and old == new,
    )
