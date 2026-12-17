import json
import os
from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from importlib import import_module
from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .evaluation_adapter import load_evaluation_bundle
from .semantic.alignment import AlignmentThresholds
from .semantic.audit import Verifier, build_audit
from .semantic.ingestion import (
    MAX_PDF_BYTES,
    EmptyDocumentError,
    InputTooLargeError,
    UnreadablePdfError,
    extract_pdf,
    segment_document,
)
from .semantic.models import AuditRequest, AuditResponse, ExtractResponse
from .semantic.param2 import Param2Client, Param2ConfigError, Param2UpstreamError


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    defaults = AlignmentThresholds()
    try:
        application.state.thresholds = AlignmentThresholds(
            candidate_threshold=float(
                os.getenv("ARTHGUARD_CANDIDATE_THRESHOLD", str(defaults.candidate_threshold))
            ),
            confident_threshold=float(
                os.getenv("ARTHGUARD_CONFIDENT_THRESHOLD", str(defaults.confident_threshold))
            ),
            ambiguity_margin=float(
                os.getenv("ARTHGUARD_AMBIGUITY_MARGIN", str(defaults.ambiguity_margin))
            ),
        )
    except ValueError:
        application.state.thresholds = None

    with ExitStack() as resources:
        try:
            application.state.param2 = resources.enter_context(Param2Client.from_env())
        except (Param2ConfigError, OSError):
            application.state.param2 = None
        yield


app = FastAPI(title="ArthGuard", lifespan=lifespan)
origins = ["http://localhost:5173"]
for candidate_origin in os.environ.get("ARTHGUARD_FRONTEND_ORIGIN", "").split(","):
    deployment_origin = candidate_origin.strip().rstrip("/")
    if deployment_origin.startswith(("https://", "http://")) and deployment_origin not in origins:
        origins.append(deployment_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


_REPO_ROOT = Path(__file__).resolve().parents[2]


@app.get("/api/evaluation")
def evaluation() -> dict[str, Any]:
    """Return measured held-out evaluation artifacts when available, else null."""
    return load_evaluation_bundle(_REPO_ROOT)


@app.exception_handler(RequestValidationError)
async def request_validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


@app.post("/api/extract")
def extract(file: Annotated[UploadFile, File()]) -> ExtractResponse:
    try:
        return extract_pdf(file.file.read(MAX_PDF_BYTES + 1))
    except InputTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from None
    except UnreadablePdfError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


def load_verifier() -> Verifier:
    package = f"{__package__}.verification"
    module = f"{package}.rules"
    unavailable = (
        "Verification rules are unavailable. Merge the verification engine to enable live audit."
    )
    try:
        rules = import_module(module)
    except ModuleNotFoundError as exc:
        if exc.name not in (package, module):
            raise
        raise HTTPException(status_code=503, detail=unavailable) from None
    verify_pair = getattr(rules, "verify_pair", None)
    classify_rights = getattr(rules, "classify_rights", None)
    if not callable(verify_pair) or not callable(classify_rights):
        raise HTTPException(status_code=503, detail=unavailable)
    return Verifier(verify_pair, classify_rights)


@app.post("/api/audit")
def audit(payload: AuditRequest, request: Request) -> AuditResponse:
    if payload.source_language == payload.target_language:
        raise HTTPException(
            status_code=400, detail="Choose English and Tamil in either source/target order."
        )
    try:
        source = segment_document(payload.source_text, "s")
        target = segment_document(payload.target_text, "t")
    except InputTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from None
    except EmptyDocumentError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    verifier = load_verifier()
    thresholds = request.app.state.thresholds
    if thresholds is None:
        raise HTTPException(status_code=503, detail="Alignment thresholds are misconfigured.")
    client = request.app.state.param2
    if client is None:
        raise HTTPException(status_code=503, detail="Param 2 credentials or endpoint are unavailable.")
    try:
        vectors = client.embed([clause.text for clause in source + target])
        return build_audit(payload, source, target, vectors, thresholds, verifier)
    except Param2UpstreamError:
        raise HTTPException(
            status_code=502, detail="Param 2 could not return usable embeddings. Try again."
        ) from None
