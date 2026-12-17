from fastapi import APIRouter

from . import udemy, youtube

router = APIRouter(prefix="/transcript")
router.include_router(youtube.router)
router.include_router(udemy.router)
