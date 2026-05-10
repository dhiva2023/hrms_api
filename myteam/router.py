from fastapi import APIRouter
from myteam.team_directory.routes import router as team_directory_router

router = APIRouter()

router.include_router(team_directory_router, prefix="/team-directory", tags=["Myteam - team directory"])