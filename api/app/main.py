from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.app.routers import products

app = FastAPI(title="Lakehouse API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.include_router(products.router)
