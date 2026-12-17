from fastapi import APIRouter, status

from app.api.deps import SessionDep
from app.schemas.user import RefreshRequest, TokenPair, UserCreate, UserLogin, UserOut
from app.services.auth import AuthService


router = APIRouter(prefix="/auth", tags=["Аутентификация"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="Регистрация")
async def register(data: UserCreate, session: SessionDep):
    return await AuthService(session).register(data)


@router.post("/login", response_model=TokenPair, summary="Получение access и refresh токенов")
async def login(data: UserLogin, session: SessionDep):
    return await AuthService(session).login(data)


@router.post("/refresh", response_model=TokenPair, summary="Обновление пары токенов")
async def refresh(data: RefreshRequest, session: SessionDep):
    return await AuthService(session).refresh(data.refresh_token)
