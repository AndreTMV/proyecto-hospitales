import socket
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

from .config import settings
from .database import ensure_indexes, get_client
from .schema import schema


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        ensure_indexes()
    except Exception:
        pass
    yield


app = FastAPI(
    title="Sanabase - API GraphQL",
    description=(
        "API GraphQL en Python (Strawberry + FastAPI + MongoDB) con el mismo CRUD "
        "completo del consultorio medico Sanabase."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

graphql_router = GraphQLRouter(schema, graphql_ide="graphiql")
app.include_router(graphql_router, prefix="/graphql")


@app.get("/")
def root():
    return {
        "proyecto": "Sanabase",
        "servicio": "GraphQL API (Python / Strawberry)",
        "instancia": socket.gethostname(),
        "graphql_endpoint": "/graphql",
        "health": "/health",
    }


@app.get("/health")
def health():
    get_client().admin.command("ping")
    return {
        "status": "ok",
        "service": "sanabase-graphql",
        "instancia": socket.gethostname(),
        "database": settings.MONGO_DB,
    }
