# routers/health_router.py
from fastapi import APIRouter

router = APIRouter(tags=["Health"])

@router.get("/ht")
async def health_check():
    return {"status": "ok"}