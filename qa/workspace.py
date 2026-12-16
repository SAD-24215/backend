import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "qa" / ".work"
SEED = "7aa42e0c00811bcdf95e72d86c5d9a273a5ceabd"
FIXTURES = {
    "scripts/seed_demo_content.py": "beb37e7dd33965d7917de651ceee37d4a390626c1753a360a624468359640a6d",
    "scripts/seed_demo_users.py": "2dec41ba0e6d748399031d46b799ac80d6664a1ca295f29f34cb36fb8abb5e22",
    "images/test_image.jpg": "dfc1aa8f8b8c3dc20e71e1281e106f31fbfa445c06444ba9700682fef9a7603a",
}


def git(*args):
    return subprocess.check_output(
        ["git", "-C", str(ROOT), *args], env=dict(os.environ, GIT_NO_LAZY_FETCH="1")
    )


def prepare_workspace():
    if sys.version_info < (3, 12) or not __debug__:
        raise SystemExit("Требуется Python 3.12 или новее без оптимизации.")
    if LOCAL.resolve() != LOCAL or LOCAL.is_symlink():
        raise SystemExit("Недопустимый путь qa/.work")
    LOCAL.mkdir(exist_ok=True)
    revision = git("rev-parse", "HEAD").decode("ascii").strip()
    app = LOCAL / ("runtime-" + revision)
    if not app.exists():
        archive = git(
            "archive",
            "--format=tar",
            revision,
            "app",
            "alembic",
            "alembic.ini",
            "main.py",
            "pytest.ini",
            "tests",
        )
        with tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
            stage = Path(tmp) / "runtime"
            stage.mkdir()
            with tarfile.open(fileobj=io.BytesIO(archive)) as files:
                for member in files:
                    if not (member.isfile() or member.isdir()):
                        raise RuntimeError(member.name)
                    files.extract(member, stage, filter="data")
            for name, digest in FIXTURES.items():
                try:
                    data = git("cat-file", "blob", f"{SEED}:{name}")
                except subprocess.CalledProcessError:
                    raise SystemExit(
                        "Нет демоданных. Выполните git fetch origin seed-demo-data и повторите запуск."
                    ) from None
                if hashlib.sha256(data).hexdigest() != digest:
                    raise RuntimeError(name)
                target = stage / name
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(data)
            stage.rename(app)
    if app.is_symlink() or app.resolve() != app or (app / ".env").exists():
        raise RuntimeError("Небезопасный рабочий каталог")
    for name, digest in FIXTURES.items():
        if hashlib.sha256((app / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(name)
    return app


def check_tools():
    binaries = ["initdb", "postgres", "pg_isready", "pg_ctl", "psql", "redis-server"]
    missing = [
        name
        for name in binaries
        if not shutil.which(name)
        and not (name == "redis-server" and (LOCAL / "redis" / "redis-server.exe").is_file())
    ]
    if missing:
        raise SystemExit("Не найдены программы: " + ", ".join(missing))
