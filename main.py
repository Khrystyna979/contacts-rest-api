from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi_limiter import FastAPILimiter
from src.routes import contacts
from src.routes import auth
from src.routes import users
from src.config.redis import redis_client
from src.services.auth import user_identifier
from fastapi.middleware.cors import CORSMiddleware
from src.config.config import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    await FastAPILimiter.init(redis_client, identifier=user_identifier)
    yield
    await FastAPILimiter.close()

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.CORS_ORIGIN],
    allow_methods=['*'],
    allow_headers=['*'],
)

app.include_router(contacts.router, prefix='/api')
app.include_router(auth.router, prefix='/api')
app.include_router(users.router, prefix='/api')

@app.get("/")
def read_root():
    return {"message": "Contact managment tool"}