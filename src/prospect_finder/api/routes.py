from fastapi import APIRouter

from prospect_finder.modules.auth.routes import router as auth_router

api_router = APIRouter()

api_router.include_router(auth_router)
