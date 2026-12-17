import logging

import anyio
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_token_pair, decode_token, hash_password, verify_password
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.user import UserCreate, UserLogin, UserUpdate
from app.services.exceptions import DomainError


logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

    async def register(self, data: UserCreate) -> User:
        email = str(data.email).lower()
        if await self.users.get_by_email(email):
            raise DomainError(409, "Пользователь с таким email уже существует")
        hashed = await anyio.to_thread.run_sync(hash_password, data.password)
        user = User(name=data.name.strip(), email=email, password_hash=hashed, role="customer")
        self.session.add(user)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise DomainError(409, "Пользователь с таким email уже существует") from exc
        await self.session.refresh(user)
        logger.info("Зарегистрирован пользователь id=%s", user.id)
        return user

    async def login(self, data: UserLogin) -> dict[str, str]:
        user = await self.users.get_by_email(str(data.email).lower())
        valid = user is not None and await anyio.to_thread.run_sync(
            verify_password, data.password, user.password_hash
        )
        if not valid:
            raise DomainError(401, "Неверный email или пароль")
        logger.info("Выполнен вход пользователя id=%s", user.id)
        return create_token_pair(user.id)

    async def refresh(self, refresh_token: str) -> dict[str, str]:
        payload = decode_token(refresh_token, "refresh")
        if payload is None:
            raise DomainError(401, "Недействительный или истёкший refresh token")
        user = await self.users.get(int(payload["sub"]))
        if user is None:
            raise DomainError(401, "Пользователь не найден")
        return create_token_pair(user.id)

    async def update_profile(self, user: User, data: UserUpdate) -> User:
        changes = data.model_dump(exclude_unset=True)
        if "email" in changes:
            changes["email"] = str(changes["email"]).lower()
        for field, value in changes.items():
            setattr(user, field, value)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise DomainError(409, "Пользователь с таким email уже существует") from exc
        await self.session.refresh(user)
        return user
