import asyncio
import json
import platform
import sys
from datetime import date, time, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType
from unittest.mock import AsyncMock, patch

import pydantic
from workspace import prepare_workspace

sys.path.insert(0, str(prepare_workspace()))
from app.consts.dto import DayDetails, ScheduleDay, ScheduleHour
from scripts.seed_demo_content import DEMO_CENTER, MODELS

RUNTIME = Path(sys.path[0])


def load(name, file):
    spec = spec_from_file_location(name, RUNTIME / "app" / file)
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def repo_annotation(name):
    module = ModuleType(name)
    setattr(module, name, type(name, (), {}))
    return module


info = load("center_models", "features/info/schemas.py")
slots = load("slot_models", "features/schedule/schemas.py")
with patch.dict(
    sys.modules,
    {
        "app.repositories.schedule_repository": repo_annotation("ScheduleRepository"),
        "app.repositories.marshal_repository": repo_annotation("MarshalRepository"),
    },
):
    schedule = load("schedule_service", "services/schedule_service.py")
    marshal = load("marshal_service", "services/marshal_service.py")


rows = []


def record(case, req, role, data, steps, expected, actual, check, **detail):
    rows.append(
        dict(
            id=case,
            iteration=int(case[1]),
            req=req,
            role=role,
            level="Компонент",
            data=data,
            steps=steps,
            expected=expected,
            actual=actual,
            status="PASS" if check else "FAIL",
            method="Авто",
            evidence="evidence/components.json",
            detail=dict(python=platform.python_version(), pydantic=pydantic.__version__, **detail),
        )
    )


def verdict(schema, **payload):
    try:
        schema.model_validate(payload)
    except pydantic.ValidationError as e:
        return [error["type"] for error in e.errors()]
    return []


def content():
    address, rules = DEMO_CENTER
    center = info.CartingPayload(address=address, rules=rules)
    models = [
        info.AddCartModelPayload(name=m.name, description=m.description, price=m.price)
        for m in MODELS
    ]
    prices = {m.name: m.price for m in models}
    record(
        "K1-01",
        "0.2 №6",
        "Клиент",
        "DEMO_CENTER и MODELS штатного seed_demo_content.",
        "Передать адрес и правила в CartingPayload, все тарифы в AddCartModelPayload.",
        "Схемы принимают тексты, Junior 700, Sport 1000, Pro 1400 ₽.",
        f"Адрес {len(center.address)} знаков, правила {len(center.rules)}. "
        + ", ".join(f"{m.name} {m.price} ₽" for m in models)
        + ". Без вставки в БД.",
        center.address
        and center.rules
        and len(models) == 3
        and all(m.description for m in models)
        and prices == {"Junior": 700, "Sport": 1000, "Pro": 1400},
        center=center.model_dump(),
        models=[m.model_dump() for m in models],
    )

    checks = {
        "price_0": verdict(
            info.UpdateCartModelPayload, id=2, name="Sport", price=0, description=""
        ),
        "price_negative": verdict(
            info.UpdateCartModelPayload, id=2, name="Sport", price=-1, description=""
        ),
        "rules_1000": verdict(info.CartingPayload, address=address, rules="Я" * 1000),
        "rules_1001": verdict(info.CartingPayload, address=address, rules="Я" * 1001),
    }
    descriptions = ["0 ₽", "−1 ₽", "1000 знаков", "1001 знак"]
    record(
        "K1-02",
        "№14",
        "Администратор",
        "Sport с ID 2, цены 0 и −1 ₽. Правила из 1000 и 1001 знака.",
        "Вызвать UpdateCartModelPayload и CartingPayload на границах полей.",
        "По схемам допустимы 0 ₽ и 1000 знаков, отклонены −1 ₽ и 1001 знак.",
        "Отклонены варианты "
        + ", ".join(k for k, errors in zip(descriptions, checks.values()) if errors)
        + ".",
        checks
        == {
            "price_0": [],
            "price_negative": ["greater_than_equal"],
            "rules_1000": [],
            "rules_1001": ["string_too_long"],
        },
        errors=checks,
    )

    sport = next(m for m in models if m.name == "Sport")
    before = dict(center=center.model_dump(), model=dict(id=2, **sport.model_dump()))
    changed = dict(
        center=dict(address=address, rules=rules + "\nQA-2. Перед выездом проверьте шлем."),
        model=dict(before["model"], price=1100, description="QA-2. Тариф для пилотов с опытом."),
    )
    versions = []
    for version in (before, changed, before):
        body = {}
        for key, schema in (
            ("center", info.CartingPayload),
            ("model", info.UpdateCartModelPayload),
        ):
            raw = schema.model_validate(version[key]).model_dump_json()
            body[key] = schema.model_validate_json(raw).model_dump()
        versions.append(body)
    record(
        "K2-01",
        "C1 №14",
        "Администратор",
        "Исходный Sport, изменённая цена 1100 ₽, метка QA-2 в правилах и описании.",
        "Сериализовать исходные, изменённые и исходные данные в JSON. Сравнить после разбора.",
        "После разбора совпадают цены, тексты и адрес каждой версии.",
        "Цены "
        + " → ".join(str(v["model"]["price"]) for v in versions)
        + f" ₽. Совпало версий {sum(v == w for v, w in zip(versions, (before, changed, before)))}/3. Только JSON.",
        versions == [before, changed, before] and sport.price == 1000,
        versions=versions,
    )


def intervals():
    values = [
        ("10:00", "11:00"),
        ("10:30", "11:30"),
        ("11:00", "12:00"),
        ("12:00", "13:00"),
        ("12:00", "12:00"),
        ("13:00", "12:00"),
        ("12:00+03:00", "13:00+03:00"),
    ]
    results = {}
    for schema, extra in [(slots.CreateHourPayload, {}), (slots.UpdateHourPayload, dict(id=19))]:
        results[schema.__name__] = [
            verdict(schema, day_id=7, start_time=start, end_time=end, **extra)
            for start, end in values
        ]
    record(
        "K2-02",
        "S2 S3 №11",
        "Администратор",
        "День 7. Начало в 10:00, 10:30, 11:00 и 12:00, длительность час. Три неверных примера.",
        "По одному передать интервалы в схемы создания и изменения. Проверить равные, обратные границы и смещение UTC.",
        "Обе схемы принимают четыре локальных интервала по отдельности и отклоняют три некорректных.",
        f"Создание приняло {results['CreateHourPayload'].count([])}/7, изменение "
        f"{results['UpdateHourPayload'].count([])}/7. Конфликт с существующими записями вне проверки.",
        all(errors == [[]] * 4 + [["value_error"]] * 3 for errors in results.values()),
        intervals=values,
        errors=results,
    )


class Wednesday(date):
    @classmethod
    def today(cls):
        return date(2026, 12, 16)


D = Wednesday.today()


async def week(days):
    repository = AsyncMock()
    repository.get_day.side_effect = days.get
    with patch.object(schedule, "date", Wednesday):
        result = await schedule.ScheduleService(repository).get_week()
    calls = [call.args[0].isoformat() for call in repository.get_day.await_args_list]
    body = slots.WeekResponse.model_validate({"days": result}, from_attributes=True)
    return dict(queries=calls, response_model=body.model_dump(mode="json"))


async def calendar():
    dates = [D + timedelta(days=n) for n in range(-3, 8)]
    source = {
        d: ScheduleDay(i, d, (ScheduleHour(time(10), time(11), i + 100),), None)
        for i, d in enumerate(dates, 1)
    }
    info_week = await week(source)
    actual = [day["date"] for day in info_week["response_model"]["days"]]
    expected = [f"2026-12-{n}" for n in range(14, 21)]
    rolling = [f"2026-12-{n}" for n in range(16, 23)]
    points = {"D−1": 15, "D": 16, "D+6": 22, "D+7": 23}
    record(
        "K2-03",
        "S1 S5 №3",
        "Клиент",
        "Фиксированная среда 16.12.2026. По слоту с 13 по 23 декабря в тестовом репозитории.",
        "Вызвать ScheduleService.get_week и WeekResponse. Сравнить запросы и выдачу с двумя окнами.",
        "По календарному контракту сервиса 14–20 декабря. Вариант устава D…D+6 даёт 16–22 декабря.",
        "Декабрь, получены "
        + ", ".join(s[-2:] for s in actual)
        + ". "
        + ", ".join(
            f"{name} " + ("включён" if f"2026-12-{n}" in actual else "исключён")
            for name, n in points.items()
        )
        + ". Проверяется только контракт сервиса.",
        actual == expected == info_week["queries"],
        source=[d.isoformat() for d in dates],
        calendar=expected,
        rolling=rolling,
        **info_week,
    )
    empty_day = await week({D: ScheduleDay(7, D, (), None)})
    record(
        "K2-04",
        "S1 S5 U1 №3",
        "Клиент",
        "На неделе есть только день 7 от 16.12.2026 без интервалов.",
        "Прочитать неделю через сервис с тестовым репозиторием. Сериализовать WeekResponse.",
        "В модели ровно один день с пустым массивом hours.",
        json.dumps(empty_day["response_model"]),
        empty_day["response_model"]
        == {"days": [dict(id=7, date=D.isoformat(), hours=[], marshal_id=None)]},
        **empty_day,
    )
    empty_week = await week({})
    record(
        "K2-05",
        "S5 U1 №3",
        "Клиент",
        "Тестовый репозиторий не содержит рабочих дней.",
        "Получить неделю через сервис и собрать WeekResponse.",
        "Сервис опрашивает семь дат, в модели пустой массив days.",
        f"Запросов дат {len(empty_week['queries'])}. " + json.dumps(empty_week["response_model"]),
        empty_week["queries"] == expected and empty_week["response_model"] == {"days": []},
        **empty_week,
    )


async def assignment():
    hours = (ScheduleHour(time(10), time(11), 18), ScheduleHour(time(12), time(13), 19))
    day = ScheduleDay(7, D, hours, 3)
    before = await week({D: day})
    repository = AsyncMock()
    repository.set_marshall_on_day.side_effect = lambda key, value: DayDetails(key, D, value)
    result = await marshal.MarshalService(repository).remove_marshall_from_day(day.id)
    calls = [list(call.args) for call in repository.set_marshall_on_day.await_args_list]
    record(
        "K2-06",
        "S3 №9",
        "Маршал",
        "16.12.2026, день 7, интервалы 18 и 19, маршал 3.",
        "На модели дня с двумя интервалами вызвать remove_marshall_from_day. Проверить аргументы тестового репозитория.",
        "По контракту сервиса передаются ID дня и пустое назначение. Отказ от отдельного заезда требует уточнения.",
        "Вызовы set_marshall_on_day "
        + json.dumps(calls)
        + ". Проверяется передача параметров, без БД.",
        calls == [[7, None]]
        and result == DayDetails(7, D, None)
        and len(before["response_model"]["days"][0]["hours"]) == 2,
        before=before["response_model"],
        arguments=calls,
    )


async def main():
    content()
    intervals()
    await calendar()
    await assignment()
    print(json.dumps(rows, indent=2, ensure_ascii=False))
    return int(any(r["status"] != "PASS" for r in rows))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(asyncio.run(main()))
