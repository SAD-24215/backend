import ast
import hashlib
import secrets
import sys
from datetime import datetime, timedelta

import requests
from bench import APP, ROLES, URL, write
from slots import test_slots

sys.path.insert(0, str(APP))
from scripts.seed_demo_content import DEMO_CENTER, MODELS

WEEK = "shedule/week"
DAYS = "shedule/days"
HOURS = "shedule/hours"
A, C, M = "admin", "customer", "marshal"
RU = {A: "Администратор", C: "Клиент", M: "Маршал", None: "Без входа"}


def routes():
    expected = set()
    for path in (APP / "app/features").glob("*/route.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and ast.unparse(node.func.value) == "router"
            ):
                expected.add(node.func.attr.upper() + " " + node.args[0].value)
    return expected


class Probe:
    def __init__(self, b):
        self.b = b
        self.auth = {}
        self.log = []
        self.rows = []
        self.dest = b.out / "http"
        self.dest.mkdir()

    def call(self, method, path, role=None, body=None):
        assert self.b.api.poll() is None
        headers = {} if role is None else {"Authorization": "Bearer " + self.auth[role]}
        r = self.b.http.request(
            method,
            URL + "/api/v1/" + path,
            json=body,
            headers=headers,
            timeout=10,
            allow_redirects=False,
        )
        obj = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        entry = dict(
            method=method, path="/api/v1/" + path, role=RU.get(role, "Тест"), status=r.status_code
        )

        if path.startswith(
            ("info", "cart_models", "shedule/", "carts/available", "roles", "marshals")
        ):
            if body is not None:
                entry["input"] = body
            if r.ok:
                entry["result"] = obj
        if path == "recordings" and r.status_code == 201:
            entry["slot"] = obj["available_hours_id"]
            entry["model"] = body["cart_model_id"]
        self.log.append(entry)
        return r.status_code, obj

    def record(self, id, req, role, data, steps, expected, actual, ok, level="API"):
        assert id not in [x["id"] for x in self.rows]
        status = ("PASS" if ok else "FAIL") if ok is not None else "BLOCKED"
        row = dict(
            id=id,
            iteration=int(id[1]),
            req=req,
            role=role,
            level=level,
            data=data,
            steps=steps,
            expected=expected,
            actual=actual,
            status=status,
            method="Авто",
            evidence=f"http/{id}.json",
        )
        write(
            self.dest / (id + ".json"),
            dict(
                run=self.b.slug,
                at=datetime.now().astimezone().isoformat(),
                case=row,
                observations=self.log,
            ),
        )
        self.rows.append(row)
        self.log = []
        write(self.b.out / "api.json", self.rows)
        print(id, status, flush=True)

    def login(self, role):
        code, res = self.call("POST", "sessions", None, self.b.accounts[role])
        self.auth[role] = res["access_token"]
        rc, got = self.call("GET", "roles", role)
        return (code, rc, got.get("role"))

    def start(self):
        b = self.b
        b.start()
        doc = b.doc
        actual = {
            method.upper() + " " + p for p, methods in doc["paths"].items() for method in methods
        }
        self.log.append(
            dict(openapi=doc["openapi"], actual=sorted(actual), features=sorted(routes()))
        )
        self.record(
            "H1-01",
            "0.2 0.3 №4 №6",
            "QA",
            "Чистый старт qa_demo",
            "GET /openapi.json, сверить пары метод + путь с декораторами app/features.",
            "Все операции из route.py присутствуют.",
            f"{len(doc['paths'])} путей, {len(actual)} операций. Разница {sorted(actual ^ routes())}.",
            actual == routes(),
        )
        for i, r in enumerate(ROLES, 2):
            result = self.login(r)
            self.record(
                f"H1-0{i}",
                "0.3 №4",
                RU[r],
                f"Демо {r}",
                "POST sessions, затем GET roles в том же сеансе.",
                f"200, 200 и роль {r}.",
                str(result),
                result == (200, 200, r),
            )
        new = {"login": "qa.registration@example.com", "password": secrets.token_hex(16)}
        code, res = self.call("POST", "users", None, new)
        login, sess = self.call("POST", "sessions", None, new)
        self.auth["new"] = sess["access_token"]
        role = self.call("GET", "roles", "new")
        ok = (
            code == 201
            and login == 200
            and res["system_id"] == sess["system_id"]
            and role == (200, {"role": C})
        )
        self.record(
            "H1-05",
            "№4",
            "Новый клиент",
            "Уникальный синтетический email",
            "POST users, войти через sessions, сверить идентичность и GET roles.",
            "201, 200, одна учётная запись customer.",
            f"{code}, {login}, совпадение ID {res['system_id'] == sess['system_id']}, {role}.",
            ok,
        )
        codes = [
            self.call("POST", "users", None, new)[0],
            self.call("POST", "users", None, dict(new, login="invalid"))[0],
            self.call("POST", "sessions", None, dict(new, password=secrets.token_hex(13)))[0],
        ]
        self.record(
            "H1-06",
            "№4",
            "Клиент",
            "Существующий email, некорректный формат, неверный пароль",
            "Повторить регистрацию, отправить некорректный email, выполнить вход с неверным паролем.",
            "409, 422 и 401 по контракту.",
            str(codes),
            codes == [409, 422, 401],
        )
        code, g = self.call("POST", "users/id")
        rc, again = self.call("POST", "sessions/id", None, dict(system_id=g["system_id"]))
        self.auth["guest"] = again["access_token"]
        check = self.call("GET", "roles", "guest")
        self.record(
            "H1-07",
            "№4",
            "Гость",
            "Без email",
            "POST users/id, затем sessions/id по выданному ID, проверить roles.",
            "201, повторный вход 200 с тем же ID, роль customer.",
            f"{code}, {rc}, тот же ID {g['system_id'] == again['system_id']}, {check}.",
            code == 201
            and rc == 200
            and g["system_id"] == again["system_id"]
            and check == (200, {"role": C}),
        )
        rc, self.orig = self.call("GET", "info")
        info = self.orig
        prices = {
            m["name"]: (m["price"], m["cart_count"], m["description"]) for m in info["price_list"]
        }
        self.models = {m["name"]: m["cart_model_id"] for m in info["price_list"]}
        self.record(
            "H1-08",
            "0.2 №6",
            "Без входа",
            "V0 из штатного сидера",
            "GET info, сравнить адрес, правила, тексты, цены и общее количество.",
            "Тексты без потерь, Junior 700 × 4, Sport 1000 × 4, Pro 1400 × 2.",
            f"HTTP {rc}, центр совпал {(info['address'], info['rules']) == DEMO_CENTER}. "
            + str({k: v[:2] for k, v in prices.items()}),
            rc == 200
            and (info["address"], info["rules"]) == DEMO_CENTER
            and prices == {m.name: (m.price, m.cart_count, m.description) for m in MODELS},
        )
        photos = {m["photo_path"] for m in info["price_list"]}
        assert photos == {URL + "/images/test_image.jpg"}
        resp = b.http.get(next(iter(photos)), timeout=4, allow_redirects=False)
        digest = hashlib.sha256(resp.content).hexdigest()
        self.log.append(
            dict(
                url=resp.url,
                sha256=digest,
                bytes=len(resp.content),
                mime=resp.headers.get("Content-Type"),
            )
        )
        self.record(
            "H1-09",
            "0.2 №6",
            "Клиент",
            "photo_path трёх моделей",
            "Загрузить общий файл по HTTP и сравнить с образом в runtime.",
            "HTTP 200, image/jpeg, побайтовое совпадение.",
            f"{resp.status_code}, {resp.headers.get('Content-Type')}, {len(resp.content)} байт.",
            resp.status_code == 200
            and resp.headers.get("Content-Type") == "image/jpeg"
            and resp.content == (APP / "images/test_image.jpg").read_bytes(),
        )

    def content(self, n):
        b = self.b
        call = self.call
        orig = self.orig
        assert call("GET", "info", C) == (200, orig)
        m = next(x for x in orig["price_list"] if x["name"] == "Sport")
        p0 = dict(
            id=m["cart_model_id"], name="Sport", description=m["description"], price=m["price"]
        )
        x0 = dict(address=orig["address"], rules=orig["rules"])
        p = dict(p0, description=f"QA-{n}. Тариф для пилотов с опытом.", price=1100)
        x = dict(x0, rules=x0["rules"] + f"\nQA-{n}. Перед выездом проверьте шлем.")
        goal = dict(
            orig,
            rules=x["rules"],
            price_list=[
                dict(v, price=1100, description=p["description"]) if v == m else v
                for v in orig["price_list"]
            ],
        )
        req = "№14" if n == 1 else "C1 C2 №14"
        prefix = f"H{n}-"
        codes = [call("PUT", "info", A, x)[0], call("PUT", "cart_models", A, p)[0]]
        seen = call("GET", "info", C) == (200, goal)
        self.record(
            prefix + "10",
            req,
            "Администратор → клиент",
            f"Sport V0 → V{n}, 1000 → 1100 ₽, метка QA-{n}.",
            "Изменить rules через PUT info, цену и описание через PUT cart_models. Перечитать клиентом.",
            "Обе операции 200, видны все новые поля, остальные прежние.",
            f"{codes}, точное совпадение V{n} у клиента {seen}.",
            codes == [200, 200] and seen,
        )
        if n == 1:
            b.stop()
            b.seed()
            b.start()
            results = [self.login(r) for r in ROLES]
            check = call("GET", "info", C) == (200, goal)
            self.log.append(b.report["seed"][-1])
            self.record(
                "H1-11",
                "0.2 0.3 №14",
                "QA",
                "V1, после регистрации и гостя",
                "Остановить API, повторить оба сидера, перезапустить, войти тремя ролями и сверить GET info.",
                "Нет дублей, все входы успешны, V1 сохраняется.",
                f"{results}. V1 сохранена {check}, итоги БД {b.snapshot()}.",
                results == [(200, 200, r) for r in ROLES]
                and check
                and b.snapshot() == "5|1|3|10|9|1100|4",
                "API + БД",
            )
        updates = [call("PUT", "cart_models", A, p0)[0], call("PUT", "info", A, x0)[0]]
        check = call("GET", "info", C) == (200, orig)
        self.record(
            prefix + "17",
            req,
            "Администратор → клиент",
            f"V{n} → V0",
            "Восстановить Sport и правила, сверить полный GET info с исходным.",
            "Оба ответа 200, V0 восстановлена.",
            f"{updates}, совпадение V0 {check}.",
            updates == [200, 200] and check,
        )
        assert check

    def schedule(self):
        b = self.b
        call = self.call
        rec = self.record
        b.stop()
        b.start("qa_empty")
        code, empty = call("GET", WEEK)
        rec(
            "H2-01",
            "S5 U1 №3",
            "Без входа",
            "Отдельная qa_empty после миграций",
            "Запустить API с qa_empty, GET shedule/week.",
            "200, days пуст.",
            f"{code}, {empty}",
            (code, empty) == (200, {"days": []}),
        )
        b.stop()
        b.start()
        roles = [self.login(r) for r in ROLES]
        rec(
            "H2-02",
            "S4",
            "Три роли",
            "qa_demo после повторного сида",
            "Войти каждым аккаунтом, отдельно перечитать roles.",
            "Три ответа 200 с customer, admin, marshal.",
            str(roles),
            roles == [(200, 200, r) for r in ROLES],
        )
        now = datetime.now().astimezone()
        d = now.date()
        mon = d - timedelta(days=d.weekday())
        week = [mon + timedelta(days=i) for i in range(7)]
        bounds = {
            mon - timedelta(days=1),
            mon,
            week[-1],
            mon + timedelta(days=7),
            d - timedelta(days=1),
            d,
            d + timedelta(days=6),
            d + timedelta(days=7),
        }
        blank = next(x for x in week if x not in bounds)
        filled = [x for x in week if x != blank]
        edit, load, duty = filled[-3:]
        uid = int(b.sql("select id from users where email='demo.customer@example.com'"))
        mid = int(b.sql("select id from users where email='demo.marshal@example.com'"))
        records = []

        def prepare():
            plan = {}
            for day in sorted(bounds | {blank, edit, load, duty}):
                times = (
                    []
                    if day == blank
                    else [10, 12, 14]
                    if day == load
                    else [10, 12]
                    if day == duty
                    else [10]
                )
                dt = day.isoformat()
                days = b.sql(f"select id from days where date='{dt}'")
                if not days:
                    rc, v = call(
                        "POST", DAYS, A, dict(date=dt, marshall_id=mid if day == duty else None)
                    )
                    assert rc == 201
                    days = v["id"]
                day_id = int(days)
                assert call("GET", DAYS + f"?day_id={day_id}", A) == (
                    200,
                    dict(id=day_id, date=dt, marshall_id=mid if day == duty else None),
                )
                slots = []
                for t in times:
                    begin = f"{t}:00:00"
                    end = f"{t + 1}:00:00"
                    ids = b.sql(
                        f"select id from available_hours where day_id={day_id} and start_time='{begin}' and end_time='{end}'"
                    )
                    payload = dict(day_id=day_id, start_time=begin, end_time=end)
                    if not ids:
                        rc, value = call("POST", HOURS, A, payload)
                        assert rc == 201
                        ids = value["id"]
                    hid = int(ids)
                    assert call("GET", HOURS + f"?hour_id={hid}", A) == (200, dict(payload, id=hid))
                    slots.append(hid)
                plan[dt] = {"id": day_id, "hours": slots, "starts": times}
                for t, h in zip(times, slots):
                    wants = (
                        {"Sport": 1}
                        if (day, t) in [(load, 12), (duty, 10)]
                        else {"Junior": 4, "Sport": 4, "Pro": 1}
                        if (day, t) == (load, 14)
                        else {}
                    )
                    for name, count in wants.items():
                        k = self.models[name]
                        current = int(
                            b.sql(f"""select count(*) from runs r join run_carts rc on r.id=rc.run_id
                            join carts c on c.id=rc.cart_id where not r.is_cancelled and r.available_hours_id={h} and c.cart_model_id={k}""")
                        )
                        assert current <= count
                        for _ in range(count - current):
                            rc, value = call(
                                "POST",
                                "recordings",
                                C,
                                dict(user_id=uid, day_id=day_id, hour_id=h, cart_model_id=k),
                            )
                            assert rc == 201 and value["available_hours_id"] == h
                            records.append(value["id"])
            return plan

        plan = prepare()
        again = prepare()
        count = b.sql(
            "select (select count(*) from days),(select count(*) from available_hours),(select count(*) from runs)"
        )
        data = {
            "server": now.isoformat(),
            "D": str(d),
            "monday": str(mon),
            "edit": str(edit),
            "load": str(load),
            "marshal": str(duty),
            "blank": str(blank),
            "days": plan,
            "run_ids": records,
            "counts": count,
        }
        write(b.out / "dates.json", data)
        self.log.append(data)
        rec(
            "H2-03",
            "S1 S2 S4",
            "Администратор и клиент",
            "Дни границ, CRUD, загрузки и маршала. Один синтетический клиент, по записи на карт.",
            "Дважды подготовить дни, часы и записи через API с проверкой ID и остатка в БД.",
            "ID не меняются, 11 записей. Даты и время в dates.json.",
            f"{now.isoformat()}, дни, интервалы и записи {count}, совпадение ID {plan == again}.",
            plan == again
            and len(records) == 11
            and count == f"{len(plan)}|{sum(len(i['hours']) for i in plan.values())}|11",
            "API + БД",
        )
        code, v = call("GET", WEEK, C)
        seen = [x["date"] for x in v["days"]]
        expected = sorted(x for x in plan if str(mon) <= x <= str(week[-1]))
        self.log.append(
            dict(
                D=str(d),
                calendar=expected,
                rolling=sorted(x for x in plan if str(d) <= x <= str(d + timedelta(days=6))),
                probes=sorted(str(x) for x in bounds),
            )
        )
        rec(
            "H2-04",
            "S1 S5 U1 №3",
            "Клиент",
            f"D={d}, {now:%z}. Контрольные дни и слоты за границами.",
            "Сверить GET shedule/week с понедельником, воскресеньем, соседними датами, D−1, D, D+6, D+7.",
            "Контракт Schedule возвращает существующие дни Пн–Вс. Скользящие 7 дней требуют согласования.",
            f"HTTP {code}. Даты {', '.join(seen)}.",
            code == 200
            and seen == expected
            and all([h["id"] for h in y["hours"]] == plan[y["date"]]["hours"] for y in v["days"]),
        )
        blank_day = next(x for x in call("GET", WEEK, C)[1]["days"] if x["date"] == str(blank))
        rec(
            "H2-05",
            "S1 S5 U1 №3",
            "Клиент",
            str(blank),
            "Найти в неделе созданный день без интервалов.",
            "День присутствует с hours=[].",
            str(blank_day),
            blank_day["hours"] == [],
        )

        def slot(day):
            row = plan[str(day)]
            return row["id"], row["hours"]

        lid, slots = slot(load)
        for i, (h, want) in enumerate(zip(slots, [[4, 4, 1], [4, 3, 1], [0, 0, 0]])):
            path = f"carts/available?day_id={lid}&hour_id={h}"
            code, models = call("GET", path, C)
            got = [
                next(item["available_count"] for item in models if item["name"] == n)
                for n in ("Junior", "Sport", "Pro")
            ]
            rec(
                f"H2-0{6 + i}",
                "S1 S4 S5 №3",
                "Клиент",
                f"{load}, день {lid}, слот {h}, занято {[0, 1, 9][i]} из 9.",
                "GET " + path + ". Сравнить Junior / Sport / Pro, исключив один недоступный Pro.",
                f"200, свободно {want}.",
                f"{code}, остаток {got}.",
                code == 200 and got == want,
            )
        edit_id, h = slot(edit)
        test_slots(call, rec, edit_id, h[0], slots[1])
        did, pair = slot(duty)
        code, week_m = call("GET", WEEK, M)
        info = next(x for x in week_m["days"] if x["id"] == did)
        linked = [
            int(
                b.sql(
                    f"select count(*) from runs where available_hours_id={s} and not is_cancelled"
                )
            )
            for s in pair
        ]
        self.log.append(dict(participants=linked))
        rec(
            "H2-09",
            "S4 №8",
            "Маршал",
            f"{duty}, день {did}, слоты {pair}.",
            "GET shedule/week, сверить назначение и два интервала с тестовым днём.",
            "Маршал видит свой день и оба интервала.",
            f"{code}, день {did}, часы {[h['id'] for h in info['hours']]}.",
            code == 200 and [h["id"] for h in info["hours"]] == pair and info["marshal_id"] == mid,
        )
        rc, _ = call("GET", "recordings", M)
        paths = [p for p, methods in b.doc["paths"].items() if "get" in methods]
        self.log.append(dict(get_paths=paths, participants=linked, day=info))
        rec(
            "H2-18",
            "S4 A2 №8",
            "Маршал",
            f"День {did}, интервалы {pair}, состав в БД {linked}.",
            "Проверить операции чтения OpenAPI, GET recordings и наличие списка участников в неделе.",
            "Можно получить состав по интервалам, один клиент и пустой список.",
            f"GET recordings {rc}. В OpenAPI нет чтения списка, в неделе только часы и назначение. В БД {linked}.",
            None if rc == 405 and not any("recording" in p for p in paths) else False,
        )
        before = call("GET", WEEK, C)[1]
        code, _ = call("DELETE", f"marshals/day?day_id={did}", M)
        after = call("GET", WEEK, C)[1]
        changed = next(x for x in after["days"] if x["id"] == did)
        reset, _ = call("POST", "marshals/day", M, dict(day_id=did, marshall_id=mid))
        restored = call("GET", WEEK, C)[1] == before
        rec(
            "H2-19",
            "S3 №9",
            "Маршал → клиент",
            f"{duty}, день {did}, слоты {pair}.",
            "DELETE marshals/day по дню, перечитать клиентом, вернуть назначение POST и перечитать.",
            "По контракту назначения поле дня пустеет, оба интервала остаются. Отказ от одного требует уточнения.",
            f"DELETE {code}, marshal_id={changed['marshal_id']}, интервалы {[x['id'] for x in changed['hours']]}, POST {reset}, восстановлено {restored}.",
            code == 200 and changed == dict(info, marshal_id=None) and reset == 201 and restored,
        )
        before = call("GET", WEEK)
        b.stop()
        try:
            b.http.get(URL + "/api/v1/" + WEEK, timeout=3)
            failed = False
        except requests.ConnectionError:
            failed = True
        self.log.append(dict(api_stopped=True, connection_error=failed))
        b.start()
        after = call("GET", WEEK)
        rec(
            "H2-20",
            "U1 S5",
            "Без входа",
            "Заполненная qa_demo, тот же порт и БД.",
            "GET недели, остановить только API, повторить, поднять API и перечитать.",
            "200 → ошибка соединения → 200 с теми же данными.",
            f"{before[0]}, ошибка соединения {failed}, {after[0]}, совпадение {before == after}.",
            failed and before == after and after[0] == 200,
        )
        assert after[1] == v
        assert call("GET", "info")[1] == self.orig


def run(b):
    p = Probe(b)
    p.start()
    p.content(1)
    p.content(2)
    p.schedule()
