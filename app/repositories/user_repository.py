"""Запросы к базе данных для регистрации и входа пользователей."""

from dataclasses import dataclass
from uuid import uuid4

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.consts.dto import FoundedUser, UserIdentity
from app.consts.exceptions import (
    ClassicCredentialsAlreadySetError,
    LoginAlreadyExistsError,
)
from app.db.models import Role, User


class UserRepository:
    """Читает и записывает данные пользователей.

    Args:
        session: Асинхронная сессия SQLAlchemy для текущего запроса.
    """

    def _normalize_email(self, email: str) -> str:
        """Нормализует email для хранения и поиска."""
        return validate_email(email, check_deliverability=False).normalized

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_email(self, email: str | None) -> User | None:
        """Ищет пользователя по email.

        Args:
            email: Адрес, сохранённый при регистрации.

        Returns:
            Пользователь или ``None``, если адрес не передан, неверен или не найден.
        """
        if email is None:
            return None

        try:
            normalized_email = self._normalize_email(email)
        except EmailNotValidError:
            return None

        result = await self.session.execute(
            select(User).where(User.email == normalized_email)
        )
        return result.scalar_one_or_none()

    async def create_customer(self, *, login: str, password_hash: str) -> UserIdentity:
        """Создаёт аккаунт клиента с новым системным UUID.

        Args:
            login: Email для входа.
            password_hash: Хеш пароля для сохранения.

        Returns:
            Внутренний ID и системный UUID клиента.

        Raises:
            LoginAlreadyExistsError: Email уже занят.
        """
        return await self._create_user(
            role="customer", login=login, password_hash=password_hash
        )

    async def create_customer_with_id(self) -> UserIdentity:
        """Создаёт аккаунт с ролью customer и новым UUID для входа.

        Returns:
            Внутренний и системный идентификаторы нового пользователя.
        """
        return await self._create_user(role="customer")

    async def create_employee(
        self, *, login: str, password_hash: str, role: str
    ) -> UserIdentity:
        """Создаёт аккаунт сотрудника с новым системным UUID.

        Args:
            login: Email для входа.
            password_hash: Хеш пароля для сохранения.
            role: Имя существующей роли сотрудника.

        Returns:
            Внутренний ID и системный UUID сотрудника.

        Raises:
            LoginAlreadyExistsError: Email уже занят.
        """
        return await self._create_user(
            role=role, login=login, password_hash=password_hash
        )

    async def get_role_name(self, user_id: int) -> str | None:
        """Ищет роль пользователя по внутреннему ID.

        Args:
            user_id: Внутренний ID пользователя.

        Returns:
            Имя роли или None, если пользователь не найден.
        """
        statement = (
            select(Role.name)
            .join(User, User.role_id == Role.id)
            .where(User.id == user_id)
        )
        async with self.session.begin():
            return await self.session.scalar(statement)

    async def get_users_by_login(self, line: str) -> list[FoundedUser]:
        """Ищет клиентов (customer) по фрагменту логина.

        Args:
            line: Фрагмент логина.

        Returns:
            Список пользователей с ролью customer или пустой список.
        """
        statement = (
            select(User.id, User.email)
            .join(Role, User.role_id == Role.id)
            .where(User.email.ilike(f"%{line}%"), Role.name == "customer")
        )
        async with self.session.begin():
            rows = await self.session.execute(statement)
            return [FoundedUser(id=row.id, login=row.email) for row in rows]

    async def get_role_name_by_email(self, email: str) -> str | None:
        """Ищет роль пользователя по нормализованному email.

        Args:
            email: Email пользователя.

        Returns:
            Имя роли или None, если email не найден.

        Raises:
            EmailNotValidError: Некорректный формат адреса.
        """
        statement = (
            select(Role.name)
            .join(User, User.role_id == Role.id)
            .where(User.email == self._normalize_email(email))
        )
        return await self.session.scalar(statement)

    async def _create_user(
        self,
        *,
        role: str,
        login: str | None = None,
        password_hash: str | None = None,
    ) -> UserIdentity:
        """Создаёт аккаунт с системным UUID и указанной ролью.

        Args:
            role: Имя существующей роли пользователя.
            login: Email для входа или None для аккаунта без email.
            password_hash: Хеш пароля или None для аккаунта без пароля.

        Returns:
            Внутренний ID и системный UUID пользователя.

        Raises:
            LoginAlreadyExistsError: Email уже занят.
        """
        email = self._normalize_email(login) if login is not None else None
        role_id = select(Role.id).where(Role.name == role).scalar_subquery()
        statement = (
            insert(User)
            .values(
                name=login,
                email=email,
                password_hash=password_hash,
                system_id=str(uuid4()),
                role_id=role_id,
            )
            .on_conflict_do_nothing(index_elements=[User.email])
            .returning(User.id, User.system_id)
        )

        async with self.session.begin():
            result = await self.session.execute(statement)
            row = result.one_or_none()

        if row is None:
            raise LoginAlreadyExistsError
        return UserIdentity(id=row.id, system_id=row.system_id)

    async def get_by_system_id(self, system_id: str) -> UserIdentity | None:
        """Ищет аккаунт по системному ID.

        Args:
            system_id: Системный идентификатор из запроса.

        Returns:
            Идентификаторы пользователя или ``None``, если аккаунт не найден.
        """
        result = await self.session.execute(
            select(User.id, User.system_id).where(User.system_id == system_id)
        )
        row = result.one_or_none()
        if row is None:
            return None
        return UserIdentity(id=row.id, system_id=row.system_id)

    async def set_classic_credentials(
        self, *, system_id: str | None, login: str | None, password_hash: str | None
    ) -> UserIdentity | None:
        """Привязывает email и хеш пароля к аккаунту с входом по системному ID.

        Args:
            system_id: Системный идентификатор аккаунта.
            login: Email для входа.
            password_hash: Хеш пароля для сохранения в базе.

        Returns:
            Идентификаторы пользователя или ``None`` при отсутствии поля, неверном email
            или отсутствии подходящего аккаунта.

        Raises:
            ClassicCredentialsAlreadySetError: Email или пароль уже привязан к аккаунту.
            LoginAlreadyExistsError: Email уже занят другим аккаунтом.
        """
        if system_id is None or login is None or password_hash is None:
            return None

        try:
            email = self._normalize_email(login)
        except EmailNotValidError:
            return None

        try:
            async with self.session.begin():
                result = await self.session.execute(
                    select(User).where(User.system_id == system_id).with_for_update()
                )
                user = result.scalar_one_or_none()
                if user is None:
                    return None
                if user.email is not None or user.password_hash is not None:
                    raise ClassicCredentialsAlreadySetError

                user.name = login
                user.email = email
                user.password_hash = password_hash
                return UserIdentity(id=user.id, system_id=user.system_id)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise LoginAlreadyExistsError from exc
            raise
