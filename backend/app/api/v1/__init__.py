from fastapi import APIRouter

from app.api.v1 import auth, findings, outputs, public, qa, sources, workspaces

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(sources.router)
api_router.include_router(findings.router)
api_router.include_router(qa.router)
api_router.include_router(outputs.router)
api_router.include_router(public.router)
