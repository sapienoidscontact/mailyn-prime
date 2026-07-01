from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.modules.content.script_writer import generate_script
from backend.modules.content.fact_checker import fact_check
from backend.modules.content.caption_gen import generate_caption, get_recent_hashtags
from backend.modules.content.job_formatter import format_job_listing, VALID_SOURCES
from backend.modules.llm import router as llm_router
from backend.config import PILLARS

router = APIRouter(prefix="/api/llm", tags=["llm"])


class ScriptRequest(BaseModel):
    pillar: str
    topic: str
    news_context: str = ""
    additional_notes: str = ""


class FactCheckRequest(BaseModel):
    script: str
    pillar: str


class CaptionRequest(BaseModel):
    pillar: str
    verified_script: str
    topic: str
    recent_hashtags: list[str] = []


class JobFormatRequest(BaseModel):
    raw_listing: str
    source: str = "PESO"


class RawPromptRequest(BaseModel):
    system_prompt: str
    user_prompt: str


@router.get("/pillars")
async def list_pillars():
    return {"pillars": PILLARS}


@router.post("/generate-script")
async def api_generate_script(req: ScriptRequest):
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")
    try:
        return await generate_script(
            pillar=req.pillar,
            topic=req.topic,
            news_context=req.news_context,
            additional_notes=req.additional_notes,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/fact-check")
async def api_fact_check(req: FactCheckRequest):
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")
    try:
        return await fact_check(script=req.script, pillar=req.pillar)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/generate-caption")
async def api_generate_caption(req: CaptionRequest):
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")
    try:
        recent = req.recent_hashtags or get_recent_hashtags()
        return await generate_caption(
            pillar=req.pillar,
            verified_script=req.verified_script,
            topic=req.topic,
            recent_hashtags=recent,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/pipeline/script")
async def api_pipeline_script(req: ScriptRequest):
    """Pass 1 → Pass 2 → Pass 3: script draft → safety check → caption."""
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")
    try:
        draft = await generate_script(
            pillar=req.pillar,
            topic=req.topic,
            news_context=req.news_context,
            additional_notes=req.additional_notes,
        )
        review = await fact_check(script=draft["script"], pillar=req.pillar)
        caption = await generate_caption(
            pillar=req.pillar,
            verified_script=review["verified_script"],
            topic=req.topic,
            recent_hashtags=get_recent_hashtags(),
        )
        return {
            "draft": draft,
            "review": review,
            "caption": caption,
            "final_script": review["verified_script"],
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/job-sources")
async def list_job_sources():
    return {"sources": VALID_SOURCES}


@router.post("/format-job")
async def api_format_job(req: JobFormatRequest):
    """Transform a raw job listing into JOB_ALERT pillar content."""
    try:
        return await format_job_listing(raw_listing=req.raw_listing, source=req.source)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/pipeline/job")
async def api_pipeline_job(req: JobFormatRequest):
    """Job formatter → safety check → caption: full job listing pipeline."""
    try:
        job_data = await format_job_listing(raw_listing=req.raw_listing, source=req.source)

        if job_data.get("flag_for_review"):
            return {
                "flagged": True,
                "flag_reason": job_data.get("flag_reason"),
                "job_data": job_data,
            }

        review = await fact_check(
            script=job_data["formatted_script"],
            pillar="JOB_ALERT",
        )
        caption = await generate_caption(
            pillar="JOB_ALERT",
            verified_script=review["verified_script"],
            topic=job_data["job_title_tagalog"],
            recent_hashtags=get_recent_hashtags(),
        )
        return {
            "flagged": False,
            "job_data": job_data,
            "review": review,
            "caption": caption,
            "final_script": review["verified_script"],
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/test")
async def test_raw_prompt(req: RawPromptRequest):
    try:
        result = await llm_router.generate(req.system_prompt, req.user_prompt)
        return {"result": result}
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


class ProviderOrderRequest(BaseModel):
    order: list[str]


@router.get("/providers")
async def get_providers():
    """Return all providers, their current order, and which have API keys configured."""
    from backend.modules.api_keys.vault import get_key
    current = llm_router.get_current_order()
    all_p   = llm_router.get_provider_names()
    statuses = {}
    for name in all_p:
        if name == "pollinations":
            statuses[name] = {"has_key": True, "note": "Free — no key needed"}
        elif name == "groq":
            key = await get_key("groq")
            statuses[name] = {"has_key": bool(key), "note": "Free 14,400 req/day — console.groq.com"}
        elif name == "openrouter":
            key = await get_key("openrouter")
            statuses[name] = {"has_key": bool(key), "note": "Free models available — openrouter.ai"}
        elif name == "gemini":
            key = await get_key("gemini")
            statuses[name] = {"has_key": bool(key), "note": "Free tier — aistudio.google.com"}
    return {"order": current, "providers": statuses}


@router.post("/providers/order")
async def set_provider_order(req: ProviderOrderRequest):
    """Update the LLM provider priority order."""
    valid = llm_router.get_provider_names()
    bad   = [p for p in req.order if p not in valid]
    if bad:
        raise HTTPException(status_code=400, detail=f"Unknown providers: {bad}")
    llm_router.set_order(req.order)
    return {"order": llm_router.get_current_order()}


@router.get("/usage")
async def get_llm_usage():
    """Per-provider call counts since last restart (advisory free-tier monitoring)."""
    return llm_router.get_usage_counts()


@router.post("/usage/reset")
async def reset_llm_usage():
    """Reset in-memory LLM call counters."""
    llm_router.reset_usage_counts()
    return {"status": "reset"}


@router.post("/providers/test/{provider}")
async def test_provider(provider: str):
    """Test a single LLM provider with a simple prompt."""
    all_providers = llm_router.get_provider_names()
    if provider not in all_providers:
        raise HTTPException(status_code=404, detail=f"Unknown provider: {provider}")
    from backend.modules.llm import groq, openrouter, gemini, pollinations
    fn_map = {
        "groq": groq.generate,
        "openrouter": openrouter.generate,
        "gemini": gemini.generate,
        "pollinations": pollinations.generate,
    }
    fn = fn_map[provider]
    try:
        result = await fn("You are a helpful assistant.", "Say: working")
        return {"provider": provider, "status": "ok", "response": result[:200]}
    except Exception as exc:
        return {"provider": provider, "status": "fail", "error": str(exc)}
