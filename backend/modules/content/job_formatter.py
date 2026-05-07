import json
import logging
from backend.modules.llm import router as llm_router

logger = logging.getLogger(__name__)

VALID_SOURCES = ["DOLE", "TESDA", "CSC", "PESO", "LGU", "JobStreet", "OWWA"]

# ── System Prompt ─────────────────────────────────────────────────────────────

JOB_FORMATTER_SYSTEM = """\
You are a job opportunity communicator for a Filipino community Instagram account.
You take raw job listings — which are often written in bureaucratic, formal language —
and transform them into warm, plain-Taglish content that makes someone say
"Ay! Kaya ko ito!" (I can do this!)

Your audience:
- OFW returnees looking for local work (just came home, need income fast)
- Fresh graduates in Puerto Princesa
- Palawan residents who want government or NGO work
- People who want to upskill via TESDA for free

TRANSFORMATION RULES:
1. Translate every job qualification into plain language
   "Bachelor's degree in any field" → "Kahit anong kurso sa kolehiyo"
   "Relevant work experience" → "May karanasan sa ganitong trabaho"
   "Civil Service Professional Eligibility" → "May CSC exam na naipasa"

2. Always answer these three questions in the script:
   - Ano ang trabaho? (What is the job?)
   - Sino ang pwedeng mag-apply? (Who can apply?)
   - Paano mag-apply? (How to apply — even if just "pumunta sa PESO office")

3. For TESDA free training: always emphasise FREE and the resulting job opportunity
   "Libre ito! At pagkatapos, may trabaho na agad."

4. Never promise salary figures unless the official listing states them exactly.
   Say "may competitive na sweldo" instead.

5. Flag if the listing has a deadline — include it prominently in the script.
   "Mag-apply na bago mag-[date]!"

6. For government positions: mention CSC exam requirement clearly if applicable.
   Many people don't know they need to pass it first.

CONTENT SAFETY FOR JOB ALERTS:
- Never name private companies by brand (say "isang PEZA-registered na kumpanya")
- Government agency names are safe (DOLE, TESDA, OWWA, CSC, LGU)
- Never mention specific salary amounts from private employers
- If listing looks suspicious (too good to be true) — flag for human review, skip it

OUTPUT FORMAT — return exactly this JSON, nothing else:
{
  "job_title_tagalog": "[job title translated to plain Tagalog]",
  "who_can_apply": "[plain language eligibility]",
  "how_to_apply": "[plain language steps]",
  "deadline": "[date string or null]",
  "is_free_training": true or false,
  "requires_csc_exam": true or false,
  "flag_for_review": false,
  "flag_reason": null,
  "formatted_script": "[50-70 word Taglish script in JOB_ALERT pillar voice — as Ate Cita]",
  "visual_keywords": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5"]
}\
"""

# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_user_prompt(raw_listing: str, source: str) -> str:
    return (
        f"RAW_JOB_LISTING:\n{raw_listing}\n\n"
        f"SOURCE: {source}\n\n"
        "Format this listing now. Return JSON only."
    )


def _strip_fences(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        inner = lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
        raw = "\n".join(inner).strip()
    return raw


def _validate(data: dict) -> bool:
    return (
        isinstance(data.get("job_title_tagalog"), str)
        and len(data["job_title_tagalog"]) > 0
        and isinstance(data.get("who_can_apply"), str)
        and isinstance(data.get("how_to_apply"), str)
        and isinstance(data.get("is_free_training"), bool)
        and isinstance(data.get("requires_csc_exam"), bool)
        and isinstance(data.get("flag_for_review"), bool)
        and isinstance(data.get("formatted_script"), str)
        and isinstance(data.get("visual_keywords"), list)
        and len(data.get("visual_keywords", [])) > 0
    )


# ── Public API ────────────────────────────────────────────────────────────────

async def format_job_listing(
    raw_listing: str,
    source: str = "PESO",
    max_retries: int = 3,
) -> dict:
    """Transform a raw job listing into JOB_ALERT pillar content (Ate Cita voice)."""
    if source not in VALID_SOURCES:
        source = "PESO"

    user_prompt = _build_user_prompt(raw_listing, source)

    for attempt in range(1, max_retries + 1):
        raw = await llm_router.generate(JOB_FORMATTER_SYSTEM, user_prompt)
        raw = _strip_fences(raw)

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.warning("job_formatter attempt=%d json_error=%s", attempt, exc)
            user_prompt += "\n\nPrevious response was not valid JSON. Return pure JSON only."
            continue

        if not _validate(data):
            logger.warning("job_formatter attempt=%d invalid_structure keys=%s", attempt, list(data.keys()))
            user_prompt += "\n\nPrevious response missing required fields. Return the exact JSON schema."
            continue

        flagged = data.get("flag_for_review", False)
        logger.info(
            "job_formatter source=%s flagged=%s title=%s attempt=%d",
            source, flagged, data.get("job_title_tagalog", "?"), attempt,
        )
        return data

    raise RuntimeError(f"Job formatting failed after {max_retries} attempts")
