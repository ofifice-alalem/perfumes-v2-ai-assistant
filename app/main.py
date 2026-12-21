import logging

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from typing import Any

from app.config import BASE_DIR, get_active_model, get_ollama_host
from app.core.base import ClarificationNeeded
from app.core.registry import list_domains, list_tools
from app.router import chat_with_data


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

INDEX_FILE = BASE_DIR / "app" / "static" / "index.html"
AUDIO_DIR = BASE_DIR / "app" / "static" / "audio"
ALLOWED_ACK_CLIPS = frozenset(
    {
        "ack_general.mp3",
        "ack_seller.mp3",
        "ack_customer.mp3",
        "ack_product.mp3",
        "ack_payment.mp3",
        "ack_today.mp3",
        "ack_yesterday.mp3",
        "ack_month.mp3",
    }
)

app = FastAPI(
    title="Perfumes V2 Sales AI Assistant",
    description="Modular domain-driven AI Sales Assistant powered by project-isolated Ollama",
    version="2.0.0",
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(default="default", max_length=100)


class ChatResponse(BaseModel):
    answer: str
    data: dict[str, Any] | None = None


@app.get("/")
async def home():
    return FileResponse(INDEX_FILE)


@app.get("/static/audio/{filename}")
async def ack_audio_clip(filename: str):
    if filename not in ALLOWED_ACK_CLIPS:
        raise HTTPException(status_code=404, detail="Audio clip not found.")
    path = AUDIO_DIR / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Audio clip missing.")
    return FileResponse(path, media_type="audio/mpeg")


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "ollama_host": get_ollama_host(),
        "active_model": get_active_model(),
    }


@app.get("/tools")
async def tools_endpoint():
    return {"domains": list_domains(), "tools": list_tools()}


@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    try:
        answer, data = await run_in_threadpool(chat_with_data, request.message, request.session_id)
        return ChatResponse(answer=answer, data=data)

    except ClarificationNeeded as prompt:
        return ChatResponse(answer=str(prompt))

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception:
        logger.exception("Unhandled error while processing /chat request")
        raise HTTPException(
            status_code=500,
            detail="An internal error occurred while processing the request.",
        )
