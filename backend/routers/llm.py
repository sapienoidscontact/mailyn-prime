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
