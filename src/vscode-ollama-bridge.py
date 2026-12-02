#!/usr/bin/env python3
"""Minimal Ollama-compatible bridge for vLLM.

Implements exactly the endpoints VS Code Copilot Chat's Ollama BYOK provider
calls (see microsoft/vscode-copilot-chat ollamaProvider.ts):

  - GET  /api/version          required; must report >= 0.6.4
  - GET  /api/tags             lists models (proxied from vLLM /v1/models)
  - POST /api/show             per-model metadata incl. capabilities + context
  - POST /v1/chat/completions  transparent streaming proxy to vLLM

Configuration via environment:
  BACKEND_BASE_URL   default http://127.0.0.1:8000   (vLLM OpenAI endpoint)
  BACKEND_API_KEY    optional bearer token for vLLM (--api-key)
  REPORTED_VERSION   default 0.11.0  (must be >= 0.6.4)

Intentionally tiny: no auth, no logging of bodies, no caching beyond what
vLLM already does. The shim is reachable only over the pod's Tailscale
interface — see docs/gpu-runbook.md.
"""
from __future__ import annotations

import os
import time
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

BACKEND = os.environ.get("BACKEND_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
API_KEY = os.environ.get("BACKEND_API_KEY", "")
VERSION = os.environ.get("REPORTED_VERSION", "0.11.0")

app = FastAPI(title="hopper-ollama-bridge", version=VERSION)
_client = httpx.AsyncClient(timeout=None)


def _auth_headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    h = dict(extra or {})
    if API_KEY:
        h.setdefault("Authorization", f"Bearer {API_KEY}")
    return h


def _infer_arch(model_id: str) -> str:
    m = model_id.lower()
    for k in ("qwen3", "qwen2", "qwen", "llama", "mistral", "deepseek", "gemma", "phi"):
        if k in m:
            return k
    return "llama"


async def _list_models() -> list[dict[str, Any]]:
    r = await _client.get(f"{BACKEND}/v1/models", headers=_auth_headers())
    r.raise_for_status()
    return r.json().get("data", [])


@app.get("/api/version")
async def version() -> dict[str, str]:
    return {"version": VERSION}


@app.get("/api/tags")
async def tags() -> dict[str, Any]:
    models = await _list_models()
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out = []
    for m in models:
        arch = _infer_arch(m["id"])
        out.append(
            {
                "name": m["id"],
                "model": m["id"],
                "modified_at": now,
                "size": 0,
                "digest": "",
                "details": {
                    "parent_model": "",
                    "format": "gguf",
                    "family": arch,
                    "families": [arch],
                    "parameter_size": "",
                    "quantization_level": "",
                },
            }
        )
    return {"models": out}


@app.post("/api/show")
async def show(req: Request) -> dict[str, Any]:
    body = await req.json()
    model_id = body.get("model") or body.get("name")
    if not model_id:
        raise HTTPException(400, "missing 'model'")
    models = await _list_models()
    match = next((m for m in models if m["id"] == model_id), None)
    if match is None:
        raise HTTPException(404, f"model {model_id} not found")
    arch = _infer_arch(model_id)
    ctx = int(match.get("max_model_len") or 32768)
    basename = model_id.rsplit("/", 1)[-1]
    return {
        "template": "",
        # "tools" is required for VS Code agent mode to keep the model in the picker.
        "capabilities": ["tools"],
        "details": {"family": arch},
        "model_info": {
            "general.architecture": arch,
            "general.basename": basename,
            f"{arch}.context_length": ctx,
        },
    }


@app.post("/v1/chat/completions")
async def chat_completions(req: Request) -> Response:
    body = await req.body()
    fwd_headers = {
        k: v
        for k, v in req.headers.items()
        if k.lower() not in ("host", "content-length", "connection")
    }
    if API_KEY and "authorization" not in {k.lower() for k in fwd_headers}:
        fwd_headers["Authorization"] = f"Bearer {API_KEY}"

    upstream_req = _client.build_request(
        "POST",
        f"{BACKEND}/v1/chat/completions",
        content=body,
        headers=fwd_headers,
    )
    upstream = await _client.send(upstream_req, stream=True)

    async def relay():
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await upstream.aclose()

    return StreamingResponse(
        relay(),
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type", "application/json"),
    )


@app.get("/")
async def root() -> JSONResponse:
    return JSONResponse(
        {"status": "ok", "backend": BACKEND, "version": VERSION, "name": "hopper-ollama-bridge"}
    )
