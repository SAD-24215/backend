"""Create the three demo accounts in an explicitly selected local test database."""

import argparse
import asyncio
import sys
import warnings
from getpass import GetPassWarning, getpass

ACCOUNTS = (
    ("demo.customer@example.com", "customer"),
    ("demo.admin@example.com", "admin"),
    ("demo.marshal@example.com", "marshal"),
)
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


async def seed_users() -> int:
    from pydantic import ValidationError
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.consts.exceptions import LoginAlreadyExistsError
    from app.core.config import settings
    from app.db.models import Role
    from app.features.user.schemas import AddEmployeePayload, SignupPayload
    from app.repositories.user_repository import UserRepository
    from app.services.user_service import UserService

    if (settings.test_db_address or "").lower() not in LOCAL_HOSTS:
        print("Ошибка: TEST_DB_ADDRESS должен указывать на локальную машину.", file=sys.stderr)
        return 1

    engine = create_async_engine(settings.test_sqlalchemy_database_uri, hide_parameters=True)
    sessions = async_sessionmaker(engine)
    try:
        async with sessions() as session:
            known_roles = set(await session.scalars(select(Role.name)))
            missing_roles = {role for _, role in ACCOUNTS} - known_roles
            if missing_roles:
                print(
                    f"Ошибка: отсутствуют роли {', '.join(sorted(missing_roles))}. "
                    "Примените штатные миграции к тестовой БД.",
                    file=sys.stderr,
                )
                return 1

            repository = UserRepository(session)
            existing_roles = {
                email: await repository.get_role_name_by_email(email) for email, _ in ACCOUNTS
            }

        pending = []
        has_conflicts = False
        for email, role in ACCOUNTS:
            existing_role = existing_roles[email]
            if existing_role is None:
                pending.append((email, role))
            elif existing_role == role:
                print(f"Пропуск: {email} ({role}).")
            else:
                print(f"Конфликт: {email} уже занят учётной записью с другой ролью.", file=sys.stderr)
                has_conflicts = True
        if has_conflicts:
            return 1

        for email, role in pending:
            with warnings.catch_warnings():
                warnings.simplefilter("error", GetPassWarning)
                password = getpass(f"Пароль для {email} ({role}): ")
            try:
                if role == "customer":
                    credentials = SignupPayload(login=email, password=password)
                else:
                    credentials = AddEmployeePayload(login=email, password=password, role=role)
            except ValidationError:
                print(
                    f"Ошибка: учётные данные {email} не прошли проверку. "
                    "Пароль должен содержать от 1 до 1024 символов.",
                    file=sys.stderr,
                )
                return 1

            try:
                async with sessions() as session:
                    service = UserService(UserRepository(session))
                    password = credentials.password.get_secret_value()
                    if role == "customer":
                        await service.signup_without_id(credentials.login, password)
                    else:
                        await service.add_employee(credentials.login, password, role)
            except LoginAlreadyExistsError:
                async with sessions() as session:
                    existing_role = await UserRepository(session).get_role_name_by_email(email)
                if existing_role == role:
                    print(f"Пропуск: {email} ({role}).")
                    continue
                print(f"Конфликт: при создании {email} обнаружен занятый email.", file=sys.stderr)
                return 1

            print(f"Создано: {email} ({role}).")
        return 0
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, choices=["test"], help="Локальная тестовая БД.")
    parser.parse_args()
    print("Цель: db=test.")
    try:
        return asyncio.run(seed_users())
    except (EOFError, GetPassWarning, KeyboardInterrupt):
        print("Ошибка: для скрытого ввода пароля нужен интерактивный терминал.", file=sys.stderr)
    except Exception as error:
        # Connection and validation exceptions can contain credentials.
        print(
            f"Ошибка заполнения аккаунтов ({type(error).__name__}). "
            "Проверьте зависимости, настройки TEST_DB_*, подключение и миграции.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
