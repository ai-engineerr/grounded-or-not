"""HTTP adapter for the deterministic Grounded or Not evaluator."""

from collections import Counter
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictStr

from .claims import claims
from .classifier import assess
from .evidence import PolicyIndex

API_VERSION = "1.0"
POLICY_LIMIT = 12_000
ANSWER_LIMIT = 3_000
CLAIM_LIMIT = 30

app = FastAPI(title="Grounded or Not", version=API_VERSION, description=__doc__)
MAX_BODY_BYTES = 20_000


class BodyLimit:
    """Reject large requests before FastAPI reads or parses JSON."""

    def __init__(self, wrapped, limit: int):
        self.wrapped = wrapped
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/validate":
            await self.wrapped(scope, receive, send)
            return

        size = 0
        async def bounded_receive():
            nonlocal size
            message = await receive()
            if message["type"] == "http.request":
                size += len(message.get("body", b""))
                if size > self.limit:
                    raise BodyTooLarge()
            return message

        try:
            lengths = [value for name, value in scope["headers"]
                       if name.lower() == b"content-length"]
            if lengths and any(int(value) > self.limit for value in lengths):
                raise BodyTooLarge()
            await self.wrapped(scope, bounded_receive, send)
        except BodyTooLarge:
            body = b'{"detail":"Request body exceeds 20000 bytes."}'
            await send({"type": "http.response.start", "status": 413,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode())]})
            await send({"type": "http.response.body", "body": body})


class BodyTooLarge(Exception):
    pass


app.add_middleware(BodyLimit, limit=MAX_BODY_BYTES)


class ValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference: StrictStr = Field(max_length=POLICY_LIMIT)
    answer: StrictStr = Field(max_length=ANSWER_LIMIT)


class EvidenceResponse(BaseModel):
    text: str
    start_line: int
    end_line: int


class ClaimResponse(BaseModel):
    text: str
    verdict: Literal["SUPPORTED", "PARTIAL", "UNSUPPORTED"]
    confidence: Literal["HIGH", "MEDIUM", "LOW"]
    reason: str
    explanation: str
    evidence: list[EvidenceResponse]


class ValidationResponse(BaseModel):
    overall_verdict: Literal["SUPPORTED", "PARTIAL", "UNSUPPORTED"]
    claims: list[ClaimResponse]
    summary: dict[str, int]


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Invalid request body. Provide reference and answer as strings within the documented limits."})


@app.exception_handler(Exception)
async def internal_error(request: Request, error: Exception):
    return JSONResponse(status_code=500, content={"detail": "The request could not be evaluated."})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "api_version": API_VERSION}


@app.post("/validate", response_model=ValidationResponse)
def validate(request: ValidationRequest) -> ValidationResponse:
    if not request.reference.strip() or not request.answer.strip():
        raise HTTPException(status_code=422, detail="Reference and answer must contain text.")
    statements = list(claims(request.answer))
    if not statements:
        raise HTTPException(status_code=422, detail="Answer contains no checkable statements.")
    if len(statements) > CLAIM_LIMIT:
        raise HTTPException(status_code=422, detail=f"Answer exceeds the {CLAIM_LIMIT}-claim limit.")

    index = PolicyIndex(request.reference)
    if not index.entries:
        raise HTTPException(status_code=422, detail="Reference contains no checkable statements.")

    results = []
    for statement in statements:
        result = assess(statement, index.candidates(statement))
        results.append(ClaimResponse(
            text=statement,
            verdict=result.verdict,
            confidence=result.confidence,
            reason=result.reason,
            explanation=result.explanation,
            evidence=[EvidenceResponse(text=p.text, start_line=p.start, end_line=p.end)
                      for p in result.evidence],
        ))
    counts = Counter(item.verdict for item in results)
    summary = {name: counts[name] for name in ("SUPPORTED", "PARTIAL", "UNSUPPORTED")}
    overall = ("UNSUPPORTED" if counts["UNSUPPORTED"] else
               "PARTIAL" if counts["PARTIAL"] else "SUPPORTED")
    return ValidationResponse(overall_verdict=overall, claims=results, summary=summary)
