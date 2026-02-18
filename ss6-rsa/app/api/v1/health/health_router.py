from fastapi import APIRouter

router = APIRouter()


@router.get("/rsa/ss6/v1/health", tags=["HEALTH"])
def init():
    return {"Subsystem": "SS6-RSA-RUNNING-SUCCESSFULLY"}

