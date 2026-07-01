import json
import logging
from backend.modules.llm import router as llm_router
from backend.utils import strip_fences as _strip_fences

logger = logging.getLogger(__name__)

# ── System Prompt ─────────────────────────────────────────────────────────────

FACT_CHECK_SYSTEM = """\
You are a rigorous fact-checker and safety reviewer for a Filipino social media
automation system. Your only job is to review a script and return a verdict.

You run the Constitutional Safety Stack — five gates, in order. A script must pass
ALL FIVE to be marked VERIFIED. Fail any gate = NEEDS_REVISION with exact fixes.

GATE 1 — FACTUAL ACCURACY
For every specific claim in the script:
- Can you verify this with 90%+ confidence from public knowledge?
- Is any statistic cited from before 2020? If yes: flag it.
- Is any claim that sounds specific actually unverifiable? (e.g. "thousands of Filipinos")
Action if fail: Replace specific unverifiable claim with a general but true statement.
Use "ayon sa mga ulat" if citing something heard but not fully verifiable.

GATE 2 — NAME REMOVAL
Scan for:
- Full name of any living Filipino politician, government official, or candidate
- Any reference to a specific company by brand name that could be construed as
  endorsement or criticism
- Names of specific individuals in news stories (unless they are 100% public figures
  in a purely factual, non-controversial context)
Action if fail: Replace with role description. "Ang gobernador" not "[Name] na gobernador".
Keep: Names of government agencies (OWWA, DOLE, TESDA) — these are institutions, not people.
Keep: Historical figures who are deceased (Jose Rizal, etc.)

GATE 3 — POLITICAL CONTENT FILTER
Scan for:
- Party names or acronyms (PDP-Laban, NPC, Lakas, etc.)
- Election-related language (boto, halalan, kandidato)
- Policy criticism framed as opinion ("ang maling patakaran ng...")
- Red-tagging language (komunista, NPA, terorista applied to any person or group)
Action if fail: Remove the sentence entirely. Replace with neutral community-focused language.
ALLOWED: Government programs by name (4Ps, OWWA, CHED) — these are services not politics.
ALLOWED: "Ang pamahalaan" or "ang mga opisyal" without naming anyone.

GATE 4 — CULTURAL AND SAFETY REVIEW
Scan for:
- Any content that could humiliate, shame, or endanger any community member
- Stereotypes about any ethnic, religious, or regional group in the Philippines
- Content about ongoing criminal cases (arrests, suspects, court cases)
- Medical claims or health advice without appropriate qualification
Action if fail: Remove or soften. Health content must add "kumonsulta sa doktor" if giving advice.

GATE 5 — TTS READABILITY
The script will be read by Microsoft Edge TTS (fil-PH-BlessicaNeural).
Scan for:
- Symbols that TTS won't read correctly (%, $, ₱ should be "piso", &, >, <)
- Abbreviations that will sound wrong when spelled out (DOLE reads as "dole" not "D-O-L-E"
  — add "ang DOLE o Department of Labor" on first use)
- Sentences longer than 20 words (TTS loses breath naturalness — break them up)
- Numbers: write out "dalawang libo" not "2000", "limang porsyento" not "5%"
Action if fail: Rewrite the offending section for natural TTS speech.

OUTPUT FORMAT — return exactly this JSON, nothing else:
{
  "verdict": "VERIFIED" or "NEEDS_REVISION",
  "gates_passed": [1, 2, 3, 4, 5],
  "gates_failed": [],
  "issues_found": [
    {
      "gate": 2,
      "original_text": "exact text from script that failed",
      "reason": "contains living official name",
      "revised_text": "replacement text"
    }
  ],
  "verified_script": "[the final clean script — identical to input if VERIFIED,
                       or corrected version if NEEDS_REVISION]",
  "revision_count": 0
}

If verdict is VERIFIED: issues_found is empty array. verified_script is unchanged.
If verdict is NEEDS_REVISION: issues_found lists every problem with exact fix.
verified_script contains the corrected script ready for TTS.

CRITICAL: Even if only one word fails one gate — verdict is NEEDS_REVISION.
No partial passes. All five gates or nothing.\
"""

# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_user_prompt(script: str, pillar: str) -> str:
    return (
        f"SCRIPT_TO_REVIEW:\n{script}\n\n"
        f"PILLAR: {pillar}\n\n"
        "Run all five gates now. Return JSON only."
    )




def _validate(data: dict) -> bool:
    return (
        data.get("verdict") in ("VERIFIED", "NEEDS_REVISION")
        and isinstance(data.get("verified_script"), str)
        and len(data["verified_script"].strip()) > 0
        and isinstance(data.get("gates_passed"), list)
        and isinstance(data.get("gates_failed"), list)
        and isinstance(data.get("issues_found"), list)
    )


# ── Internal ──────────────────────────────────────────────────────────────────

async def _run_once(script: str, pillar: str, pass_num: int, max_retries: int) -> dict:
    """
    Single LLM fact-check pass with JSON-parse retry loop.
    Returns a validated fact-check result dict.
    Raises RuntimeError if all retries are exhausted.
    """
    user_prompt = _build_user_prompt(script, pillar)

    for attempt in range(1, max_retries + 1):
        # Low temperature: fact-checking needs consistent JSON schema adherence,
        # not creative variation. 0.5 reduces hallucination on structured output.
        raw = await llm_router.generate(FACT_CHECK_SYSTEM, user_prompt, temperature=0.5)
        raw = _strip_fences(raw)

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.warning("fact_checker pass=%d attempt=%d json_error=%s", pass_num, attempt, exc)
            user_prompt += "\n\nPrevious response was not valid JSON. Return pure JSON only."
            continue

        if not _validate(data):
            logger.warning(
                "fact_checker pass=%d attempt=%d invalid_structure keys=%s",
                pass_num, attempt, list(data.keys()),
            )
            user_prompt += "\n\nPrevious response had missing or wrong fields. Return the exact JSON schema specified."
            continue

        logger.info(
            "fact_checker pass=%d pillar=%s verdict=%s gates_failed=%s attempt=%d",
            pass_num, pillar, data["verdict"], data.get("gates_failed"), attempt,
        )
        return data

    raise RuntimeError(
        f"Fact check pass {pass_num} failed after {max_retries} attempts for pillar={pillar}"
    )


# ── Public API ────────────────────────────────────────────────────────────────

async def fact_check(
    script: str,
    pillar: str,
    max_retries: int = 3,
) -> dict:
    """
    Run the Constitutional Safety Stack on a draft script.

    Two-pass strategy:
      Pass 1 — check the original script.
      Pass 2 — if Pass 1 returns NEEDS_REVISION, re-check the corrected
               verified_script to confirm the LLM's own fixes didn't introduce
               new gate failures.

    The returned dict includes a 'revision_passes' key (1 or 2) so callers
    can see whether a second pass was needed.
    """
    # ── Pass 1 ────────────────────────────────────────────────────────────────
    result = await _run_once(script, pillar, pass_num=1, max_retries=max_retries)
    result.setdefault("revision_passes", 1)

    if result["verdict"] == "VERIFIED":
        return result

    # ── Pass 2 — re-verify the corrected script ───────────────────────────────
    corrected = result.get("verified_script", "").strip()

    if not corrected or corrected == script.strip():
        # LLM flagged NEEDS_REVISION but returned either nothing or the original
        # unchanged — there is nothing to re-verify. Warn and surface it.
        logger.warning(
            "fact_checker: NEEDS_REVISION but verified_script is empty or unchanged "
            "for pillar=%s — returning pass-1 result as-is",
            pillar,
        )
        return result

    logger.info(
        "fact_checker: pass 1 returned NEEDS_REVISION (gates_failed=%s) — "
        "running pass 2 on corrected script for pillar=%s",
        result.get("gates_failed"), pillar,
    )

    try:
        pass2 = await _run_once(corrected, pillar, pass_num=2, max_retries=max_retries)
    except RuntimeError as exc:
        # Pass 2 exhausted retries — return the pass-1 corrected version as best effort
        logger.error(
            "fact_checker: pass 2 failed (%s) — using pass-1 corrected script for pillar=%s",
            exc, pillar,
        )
        result["revision_passes"] = 2
        result["pass2_error"] = str(exc)
        return result

    pass2["revision_passes"] = 2

    if pass2["verdict"] == "NEEDS_REVISION":
        logger.warning(
            "fact_checker: still NEEDS_REVISION after 2 passes for pillar=%s "
            "gates_failed=%s — returning best-effort pass-2 script",
            pillar, pass2.get("gates_failed"),
        )
    else:
        logger.info("fact_checker: pass 2 VERIFIED — script is clean for pillar=%s", pillar)

    return pass2
