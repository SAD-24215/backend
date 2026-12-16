import argparse
import contextlib
import json
import os
import re
import secrets
import socket
import subprocess as sp
import sys
import time
from datetime import datetime
from pathlib import Path

import redis
import requests
from workspace import LOCAL, check_tools, prepare_workspace

APP = prepare_workspace()
HOST = "127.0.0.1"
PG, REDIS, PORT = 55437, 56387, 58037
PY = sys.executable
ROLES = ["customer", "admin", "marshal"]
URL = f"http://{HOST}:{PORT}"
HEAD = "38c7299e4e40"


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def free(port):
    for i in range(50):
        with socket.socket() as s:
            try:
                s.bind((HOST, port))
                return
            except OSError:
                if i == 49:
                    raise
                time.sleep(0.2)


def wait(proc, ready):
    for _ in range(150):
        if proc.poll() is not None:
            raise RuntimeError(f"Child exited: {proc.returncode}")
        try:
            if ready():
                return
        except (redis.RedisError, requests.RequestException, OSError):
            pass
        time.sleep(0.2)
    raise RuntimeError("Timeout")


def kill(proc):
    if proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=10)


class Bench:
    def __init__(self, new):
        if sys.flags.optimize:
            raise RuntimeError("Run without -O")
        LOCAL.mkdir(exist_ok=True)
        for port in (PG, REDIS, PORT):
            free(port)
        if new:
            slug = "run_" + secrets.token_hex(5)
            self.dir = LOCAL / slug
            self.dir.mkdir()
            write(
                self.dir / "private.json",
                {k: secrets.token_hex(32) for k in ["pg", "redis", "jwt"]},
            )
            write(
                self.dir / "credentials.json",
                {
                    r: {"login": f"demo.{r}@example.com", "password": secrets.token_hex(12)}
                    for r in ROLES
                },
            )
        else:
            slug = (LOCAL / "current.txt").read_text("ascii").strip()
            assert re.fullmatch("run_[0-9a-f]{10}", slug)
            self.dir = LOCAL / slug
        self.slug = slug
        self.out = self.dir / "results"
        self.out.mkdir(exist_ok=True)
        self.secret = read(self.dir / "private.json")
        self.accounts = read(self.dir / "credentials.json")
        self.env = {
            k: v
            for k, v in os.environ.items()
            if not k.upper().startswith(("PG", "DB_", "TEST_DB_", "REDIS_", "PYTHONPATH"))
        }
        self.env.update(
            APP_NAME=slug,
            APP_PORT=str(PORT),
            APP_HOST=HOST,
            DEBUG="false",
            IMAGES_PATH="images",
            JWT_SECRET_KEY=self.secret["jwt"],
            REDIS_PORT=str(REDIS),
            REDIS_CONTAINER=slug + "_cache",
            REDIS_PASSWORD=self.secret["redis"],
            DB_URL_PREFIX="postgresql+asyncpg://",
            PYTHONUTF8="1",
            PGCLIENTENCODING="UTF8",
            PGPASSWORD=self.secret["pg"],
            PGCONNECT_TIMEOUT="3",
            PGSSLMODE="disable",
        )
        for pre in ["DB_", "TEST_DB_"]:
            self.env.update(
                {
                    pre + k: v
                    for k, v in dict(
                        ADDRESS=HOST,
                        PORT=str(PG),
                        USER=slug,
                        PASSWORD=self.secret["pg"],
                        NAME="qa_unused" if pre == "DB_" else "qa_demo",
                        CONTAINER=slug + "_" + pre.lower(),
                    ).items()
                }
            )
        self.http = requests.Session()
        self.http.trust_env = False
        self.api = None
        self.new = new
        self.pgdir = self.dir / "cluster"
        self.log = (self.dir / "private.log").open("ab")
        self.report = {
            "revision": APP.name.removeprefix("runtime-"),
            "run": slug,
            "started": datetime.now().astimezone().isoformat(),
            "python": sys.version.split()[0],
            "ports": [PG, REDIS, PORT],
            "host": HOST,
            "migrations": {},
            "seed": [],
        }

    def run(self, *args, cwd=APP, env=None, check=True):
        p = sp.run(
            args, cwd=cwd, env=env or self.env, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=240
        )
        self.log.write(p.stdout)
        self.log.flush()
        if not check:
            self.report["pytest_exit"] = p.returncode
        if check and p.returncode:
            raise RuntimeError(
                f"{Path(args[0]).name} {args[1]} exited {p.returncode}, see private.log"
            )
        return p.stdout.decode("utf8", "replace").strip()

    def sql(self, statement, db="qa_demo"):
        return self.run(
            "psql",
            "-X",
            "-w",
            "-qAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-h",
            HOST,
            "-p",
            str(PG),
            "-U",
            self.slug,
            "-d",
            db,
            "-c",
            statement,
        )

    @contextlib.contextmanager
    def services(self):
        if self.new:
            pw = self.dir / "init.txt"
            pw.write_text(self.secret["pg"] + "\n", "ascii")
            try:
                self.run(
                    "initdb",
                    "-D",
                    "cluster",
                    "-U",
                    self.slug,
                    "--pwfile=init.txt",
                    "-A",
                    "scram-sha-256",
                    "-E",
                    "UTF8",
                    "--locale=C",
                    "--no-sync",
                    cwd=self.dir,
                )
            finally:
                pw.unlink()
            with (self.pgdir / "postgresql.conf").open("a", encoding="ascii") as f:
                f.write(
                    f"\nlisten_addresses = '{HOST}'\nport = {PG}\ncluster_name = '{self.slug}'\n"
                )
        server = sp.Popen(
            ["postgres", "-D", "cluster"],
            cwd=self.dir,
            env=self.env,
            stdout=self.log,
            stderr=sp.STDOUT,
        )
        try:
            wait(
                server,
                lambda: sp.run(
                    ["pg_isready", "-h", HOST, "-p", str(PG), "-U", self.slug, "-d", "postgres"],
                    env=self.env,
                    stdout=sp.DEVNULL,
                ).returncode
                == 0,
            )
            identity = self.sql(
                "SELECT current_setting('cluster_name'),inet_server_addr(),inet_server_port(),current_user",
                "postgres",
            )
            assert identity == f"{self.slug}|{HOST}|{PG}|{self.slug}", identity
            self.report["cluster"] = identity
            self.report["postgres"] = self.sql("show server_version", "postgres")
            if self.new:
                for db in ("qa_test", "qa_demo", "qa_empty"):
                    self.sql("CREATE DATABASE " + db, "postgres")
            (self.dir / "cache.conf").write_text(
                f'bind {HOST}\nport {REDIS}\nrequirepass {self.secret["redis"]}\nsave ""\nappendonly no\n',
                "ascii",
            )
            srv = LOCAL / "redis" / "redis-server.exe"
            proc = sp.Popen(
                [str(srv) if srv.exists() else "redis-server", "cache.conf"],
                cwd=self.dir,
                env=self.env,
                stdout=self.log,
                stderr=sp.STDOUT,
            )
            try:
                r = redis.Redis(
                    host=HOST, port=REDIS, password=self.secret["redis"], socket_connect_timeout=1
                )
                wait(proc, r.ping)
                self.report["redis"] = r.info("server")["redis_version"]
                assert r.dbsize() == 0
                print("Стенд готов", self.slug, flush=True)
                yield
            finally:
                self.stop()
                kill(proc)
        finally:
            if server.poll() is None:
                self.run("pg_ctl", "-D", "cluster", "-m", "fast", "-w", "stop", cwd=self.dir)
                server.wait(timeout=10)
            self.log.close()

    def start(self, db="qa_demo"):
        assert db in ("qa_demo", "qa_empty") and self.api is None
        free(PORT)
        self.api = sp.Popen(
            [
                PY,
                "-m",
                "uvicorn",
                "main:create_app",
                "--factory",
                "--host",
                HOST,
                "--port",
                str(PORT),
            ],
            cwd=APP,
            env=dict(self.env, DB_NAME=db),
            stdout=self.log,
            stderr=sp.STDOUT,
        )

        def ready():
            doc = self.http.get(URL + "/openapi.json", timeout=2).json()
            assert doc["info"]["title"] == self.slug
            self.doc = doc
            return True

        wait(self.api, ready)
        print("API", db, URL, flush=True)

    def stop(self):
        if self.api is not None:
            self.http.close()
            time.sleep(0.15)
            kill(self.api)
            self.api = None

    def snapshot(self):
        return self.sql("""SELECT (SELECT count(*) FROM users),(SELECT count(*) FROM cart_center_data),
         (SELECT count(*) FROM cart_models),(SELECT count(*) FROM carts),(SELECT count(*) FROM carts WHERE is_available),
         (SELECT price FROM cart_models WHERE model='Sport'),
         (SELECT count(*) FROM users WHERE password_hash LIKE '$argon2%')""")

    def seed(self, first=False, empty=False):
        assert self.api is None and self.env["TEST_DB_NAME"] == ("qa_empty" if empty else "qa_demo")
        code = """import json
import sys
from scripts import seed_demo_users

with open(sys.argv.pop(1), encoding="utf8") as file:
    accounts = json.load(file)

def supply_password(prompt):
    return next(account["password"] for account in accounts.values() if account["login"] in prompt)

seed_demo_users.getpass = supply_password
raise SystemExit(seed_demo_users.main())
"""
        a = self.run(PY, "-c", code, str(self.dir / "credentials.json"), "--db", "test")
        b = self.run(
            PY,
            "-m",
            "scripts.seed_demo_content",
            "--db",
            "test",
            *(["--init-center"] if first else []),
        )
        if empty:
            assert self.sql("select count(*) from days", "qa_empty") == "0"
            self.report["empty_accounts"] = a.count("Создано:")
            return
        self.report["seed"].append(
            dict(
                created=a.count("Создано:"),
                skipped=a.count("Пропуск:"),
                content=b.splitlines(),
                counts=self.snapshot(),
            )
        )
        write(self.out / "stand.json", self.report)

    def prepare(self):
        self.report["heads"] = self.run(PY, "-m", "alembic", "heads")
        assert HEAD in self.report["heads"]
        for db in ("qa_test", "qa_empty", "qa_demo"):
            assert (
                self.sql(
                    "select current_database(),count(*) from pg_tables where schemaname='public'",
                    db,
                )
                == db + "|0"
            )
            self.env["TEST_DB_NAME"] = db
            self.run(PY, "-m", "alembic", "-x", "db=test", "upgrade", "head")
            current = self.run(PY, "-m", "alembic", "-x", "db=test", "current")
            assert (
                HEAD in current and self.sql("select version_num from alembic_version", db) == HEAD
            )
            self.report["migrations"][db] = {"tables_before": 0, "current": HEAD}
            if db == "qa_empty":
                self.seed(True, empty=True)
            if db == "qa_test":
                result = self.run(PY, "-m", "pytest", "-q", "--tb=short", check=False)
                print(result.splitlines()[-1], flush=True)
                self.report["pytest"] = result.splitlines()[-1]
                self.report["warnings"] = [
                    line.strip().split("runtime\\app\\")[-1].split("site-packages\\")[-1]
                    for line in result.splitlines()
                    if "DeprecationWarning:" in line
                    or line.startswith("tests/")
                    and "warnings" in line
                ]
                write(self.out / "stand.json", self.report)
        self.seed(True)
        self.seed()

        assert self.snapshot() == "3|1|3|10|9|1000|3"

    def publish(self):
        write(LOCAL / "credentials.json", self.accounts)
        (LOCAL / "current.txt").write_text(self.slug, "ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Стенд QA")
    parser.add_argument("mode", choices=("preflight", "run", "serve", "empty"))
    mode = parser.parse_args().mode
    check_tools()
    if mode == "preflight":
        import importlib

        for name in (
            "alembic.config",
            "sqlalchemy",
            "asyncpg",
            "uvicorn",
            "pytest",
            "fastapi",
            "scenarios",
            "components",
        ):
            importlib.import_module(name)
        for port in (PG, REDIS, PORT):
            free(port)
        print("Среда готова.", APP.name)
        sys.exit(0)
    b = Bench(mode == "run")
    with b.services():
        if b.new:
            b.prepare()
            from scenarios import run

            run(b)
        if mode in ("serve", "empty"):
            db = "qa_empty" if mode == "empty" else "qa_demo"
            b.start(db)
            try:
                while True:
                    action = input("off / on / quit > ").strip().lower()
                    if action == "quit":
                        break
                    if action == "off":
                        b.stop()
                    if action == "on" and b.api is None:
                        b.start(db)
            except (KeyboardInterrupt, EOFError):
                pass
        else:
            b.publish()
            print("Результаты:", b.out)
            if (
                any(row["status"] == "FAIL" for row in read(b.out / "api.json"))
                or b.report["pytest_exit"]
            ):
                sys.exit(1)
