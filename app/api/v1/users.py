from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.schemas.user import UserOut, UserUpdate
from app.services.auth import AuthService


router = APIRouter(prefix="/users", tags=["Пользователи"])


@router.get("/me", response_model=UserOut, summary="Собственный профиль")
async def get_profile(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserOut, summary="Редактирование собственного профиля")
async def update_profile(data: UserUpdate, user: CurrentUser, session: SessionDep):
    return await AuthService(session).update_profile(user, data)
