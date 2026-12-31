from fastapi import APIRouter

from prospect_finder.modules.auth.routes import router as auth_router
from prospect_finder.modules.discovery.routes import router as discovery_router
from prospect_finder.modules.prospects.routes import router as prospect_router
from prospect_finder.modules.sender_accounts.routes import router as sender_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(sender_router)
api_router.include_router(prospect_router)
api_router.include_router(discovery_router)
