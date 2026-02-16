from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db
from app.routers import analytics, calls, surveys, webhooks
from app.seed import seed_survey_definitions


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables and seed default survey definitions
    init_db()
    seed_survey_definitions()
    yield


app = FastAPI(
    title="HumanTruths Interview Analytics",
    description=(
        "Backend system that receives voice interview webhooks, extracts "
        "structured answers from conversational transcripts, and provides "
        "queryable analytics."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(webhooks.router)
app.include_router(analytics.router)
app.include_router(surveys.router)
app.include_router(calls.router)


@app.get("/health", tags=["system"])
def health():
    return {"status": "healthy"}
