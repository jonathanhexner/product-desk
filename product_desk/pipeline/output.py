"""What every stage hands back: a verdict, 5-10 short bullets, questions, diagrams; checked and capped here."""

from __future__ import annotations

import json
import re
from typing import List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from product_desk.pipeline.config import MAX_BULLETS, MAX_SUMMARY_WORDS, MAX_WORDS

Verdict = Literal["like", "concerns", "block", "go", "merge", "park", "drop", "info", "pass", "fail"]
JSON_BLOCK = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)


class Diagram(BaseModel):
    model_config = ConfigDict(extra="ignore")
    title: str
    mermaid: str


class StageOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    verdict: Verdict
    summary: str
    bullets: List[str] = Field(min_length=1)
    questions: List[str] = Field(default_factory=list)
    diagrams: List[Diagram] = Field(default_factory=list)

    @field_validator("verdict", mode="before")
    @classmethod
    def _lower(cls, v: object) -> str:
        return str(v).strip().lower()


CONTRACT = f"""
## Output contract (the desk checks it)
End your reply with exactly one fenced ```json block, nothing after it:
{{"verdict": "<one of: like, concerns, block, go, merge, park, drop, info, pass, fail>",
  "summary": "<one or two sentences, at most {MAX_SUMMARY_WORDS} words>",
  "bullets": ["<5 to {MAX_BULLETS} bullets, each at most {MAX_WORDS} words, plain words>"],
  "questions": ["<questions only the owner can answer; may be empty>"],
  "diagrams": [{{"title": "<name>", "mermaid": "<mermaid source, flowchart or classDiagram>"}}]}}
Keep bullets concrete: name files, parts or numbers. No filler.
"""


def words(text: str) -> int:
    return len(text.split())


def problems(out: StageOutput) -> List[str]:
    """What breaks the length limits (the owner's rule: 5-10 bullets, 20 words each)."""
    found = []
    if len(out.bullets) > MAX_BULLETS:
        found.append(f"{len(out.bullets)} bullets; at most {MAX_BULLETS}")
    long = [i + 1 for i, b in enumerate(out.bullets) if words(b) > MAX_WORDS]
    if long:
        found.append(f"bullet(s) {', '.join(map(str, long))} longer than {MAX_WORDS} words")
    if words(out.summary) > MAX_SUMMARY_WORDS:
        found.append(f"summary longer than {MAX_SUMMARY_WORDS} words")
    if len(out.diagrams) > 3:
        found.append("more than 3 diagrams")
    return found


def trim(out: StageOutput) -> StageOutput:
    """Last resort after one retry: cut to the limits, so the page stays readable."""
    def cut(text: str, n: int) -> str:
        parts = text.split()
        return text if len(parts) <= n else " ".join(parts[:n]) + " ..."
    return out.model_copy(update={
        "bullets": [cut(b, MAX_WORDS) for b in out.bullets[:MAX_BULLETS]],
        "summary": cut(out.summary, MAX_SUMMARY_WORDS),
        "questions": out.questions[:5],
        "diagrams": out.diagrams[:3],
    })


def parse(text: str) -> Tuple[Optional[StageOutput], str]:
    """The last ```json block of a reply, checked; returns (output, error)."""
    blocks = JSON_BLOCK.findall(text or "")
    if not blocks:
        return None, "no ```json block at the end of the reply"
    try:
        return StageOutput(**json.loads(blocks[-1])), ""
    except json.JSONDecodeError as exc:
        return None, f"the json block doesn't parse: {exc}"
    except ValidationError as exc:
        return None, "the json block doesn't match the contract: " + "; ".join(
            f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:4])
