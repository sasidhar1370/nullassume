"""FastAPI application for BriefReady's verified project brief compiler."""

import os
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.extractor import analyze, gemini_configured, gemini_model_name
from app.samples import SAMPLES
from app.schemas import AnalyzeRequest, AnalyzeResponse

app = FastAPI(title="BriefReady API", version="1.0.0")
PROJECT_CUES = re.compile(
    r"\b(?:web(?:site)?|sites?|apps?|applications?|portals?|pages?|landing|stores?|shops?|e-?commerce|logos?|designs?|dashboards?|redesign|brand(?:ing)?|platform|software|systems?|tools?|build|develop|forms?|videos?|animations?|explainers?|posters?|games?|bots?|chatbots?|automation|scripts?|plugins?|extensions?|api|crm|saas|mvp|prototype|wordpress|shopify|seo|ios|android|mobile|ui|ux|thumbnails?|blogs?|portfolios?|developers?|storefronts?|catalog(?:ue)?s?|bookings?|checkouts?|newsletters?|brochures?|decks?|funnels?|integrations?|migrations?|workflows?|cms|erp|lms|react|next\.?js|flutter|figma|webflow|wix|squarespace)\b",
    re.I,
)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"detail": "Please enter between 10 and 10,000 characters of a client request."},
    )


@app.get("/api/health")
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "model": gemini_model_name(),
        "gemini_configured": gemini_configured(),
        "version": "1.0.0",
    }


@app.get("/api/samples")
def get_samples() -> list[dict[str, str]]:
    return SAMPLES


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze_brief(request: AnalyzeRequest) -> AnalyzeResponse:
    if not PROJECT_CUES.search(request.raw_text):
        raise HTTPException(
            status_code=422,
            detail="This doesn't look like a project request. Paste the client's actual message.",
        )
    return analyze(request.raw_text, force_fallback=request.force_fallback)


# Keep this after all API routes, and omit it from Vercel function deployments.
if not os.getenv("VERCEL") and Path("public").is_dir():
    app.mount("/", StaticFiles(directory="public", html=True), name="public")
