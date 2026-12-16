from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.database.db import get_db
from app.services.chatbot import answer_user_question
from app.services.dataset_store import load_active_dataframe

router = APIRouter(prefix="/api", tags=["AI Assistant"])


class ChatTurn(BaseModel):
    role: str = Field(..., max_length=32)
    text: str = Field(..., max_length=4000)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    history: list[ChatTurn] | None = Field(default=None)


@router.get("/chat/status")
def chat_engine_status():
    has_gemini = bool(settings.gemini_api_key.strip())
    return {
        "ai_provider": (
            f"Gemini ({settings.gemini_model}) + Local ML"
            if has_gemini
            else "Local ML (RF / XGBoost) + Dataset Engine"
        ),
        "gemini_enabled": has_gemini,
    }


@router.post("/chat")
def chat_with_assistant(
    payload: ChatRequest,
    db: Session = Depends(get_db),
):
    ds, df = load_active_dataframe(db)
    hist = [{"role": t.role, "text": t.text} for t in (payload.history or [])]
    response = answer_user_question(
        ds=ds,
        df=df,
        question=payload.question,
        history=hist,
    )
    return {
        "dataset_id": ds.id,
        "dataset_name": ds.name,
        **response,
    }
