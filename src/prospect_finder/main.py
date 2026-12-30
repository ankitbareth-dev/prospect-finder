from fastapi import FastAPI

from prospect_finder.api.routes import api_router

app = FastAPI(
    title="Prospect Finder API",
    description="Backend API for Prospect Finder.",
    version="0.1.0",
)


app.include_router(api_router, prefix="/api/v1")
