"""FastAPI application for the ShockT Climate route calculator."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from shockt_api.db import load_cached_data, load_country_names
from shockt_api.disruptions import router as disruptions_router
from shockt_api.nodes import init_nodes
from shockt_api.nodes import router as nodes_router
from shockt_api.parse_query import init_parse_query
from shockt_api.parse_query import router as parse_query_router
from shockt_api.paths import init_paths
from shockt_api.paths import router as paths_router
from shockt_api.routes import init_routes
from shockt_api.routes import router as routes_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    database_url = os.environ["DATABASE_URL"]
    data = load_cached_data(database_url)
    country_names = load_country_names(database_url)
    init_routes(data)
    init_paths(data)
    init_nodes(database_url)
    init_parse_query(data, country_names)
    yield


app = FastAPI(title="ShockT Climate Route Calculator", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("ALLOWED_ORIGINS", "*").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(paths_router)
app.include_router(routes_router)
app.include_router(nodes_router)
app.include_router(disruptions_router)
app.include_router(parse_query_router)
