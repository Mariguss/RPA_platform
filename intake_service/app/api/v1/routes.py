from fastapi import APIRouter

from app.api.v1.endpoints.create_customer import router as create_customer_router

routers = APIRouter()

routers.include_router(create_customer_router)