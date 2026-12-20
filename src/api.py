"""The web API (FastAPI).

    GET  /         the chat page
    POST /chat     ask the bot
    GET  /search   see what the semantic search finds, without the LLM
    GET  /health   is the API running?
    /admin         the admin panel, only when ADMIN_PASSWORD is set (see admin.py)

Start it with:  uvicorn api:app --app-dir src --reload
"""

import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from admin import create_admin_router
from config import MODEL_CACHE_DIR, WEB_DIR, Settings, load_settings
from guardrails import blocked_reply, check_input, check_output
from language import detect_language
from llm import ChatLLM, LLMError, build_messages

logger = logging.getLogger("uvicorn.error")

SORRY = {
    "en": "Sorry, I can't answer right now. Please try again in a moment.",
    "roman_ur": "Maazrat, main abhi jawab nahi de sakti. Thori der baad dobara koshish karein.",
    "ur": "معذرت، میں ابھی جواب نہیں دے سکتی۔ تھوڑی دیر بعد دوبارہ کوشش کریں۔",
}


class ChatRequest(BaseModel):
    message: str = Field(max_length=5000)
    session_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    language: str
    blocked: bool = False  # True when a guardrail answered instead of the LLM
    sources: list[str] = []  # titles of the records the search found


class SearchResult(BaseModel):
    title: str
    kind: str
    score: float
    content: str


@dataclass
class Services:
    """What the endpoints work with. The tests pass in fakes, so they need no database, model or key."""
    settings: Settings
    search: object
    sessions: object
    llm: object
    menu: object  # the dishes, for the admin panel
    chat_log: object


def create_services() -> Services:
    from chat_log import ChatLog
    from database import DataStore, connect
    from embeddings import Embedder
    from search import SemanticSearch
    from sessions import SessionStore

    settings = load_settings()
    db = connect(settings.mongodb_uri)[settings.database]
    if not settings.llm_api_key:
        logger.warning("GROQ_API_KEY is not set: /search works, /chat can't answer.")
    store = DataStore(db[settings.data_collection])
    return Services(
        settings=settings,
        search=SemanticSearch(store, Embedder(settings.embedding_model, str(MODEL_CACHE_DIR))),
        sessions=SessionStore(db[settings.sessions_collection], settings.history_turns, settings.session_ttl_hours),
        llm=ChatLLM(settings.llm_api_key, settings.llm_base_url, settings.llm_model),
        menu=store,
        chat_log=ChatLog(db[settings.chat_log_collection], settings.chat_log_days),
    )


def create_app(services: Services | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.services = services or create_services()
        yield

    app = FastAPI(title="Restaurant AI chatbot (educational version)", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/search")
    def search(request: Request, q: str = Query(min_length=1, max_length=300),
               k: int = Query(5, ge=1, le=20)) -> list[SearchResult]:
        return request.app.state.services.search.search(q, top_k=k)

    @app.post("/chat")
    def chat(body: ChatRequest, request: Request) -> ChatResponse:
        s: Services = request.app.state.services
        session = s.sessions.get_or_create(body.session_id)

        # 1. Guardrails before anything else.
        checked = check_input(body.message, s.settings.max_message_chars)
        language = detect_language(checked.text, session.get("language"))
        if not checked.allowed:
            reply = blocked_reply(checked.reason, language)
            s.chat_log.add(body.message[:s.settings.max_message_chars], reply, language, blocked=True)
            return ChatResponse(session_id=session["_id"], language=language, blocked=True, reply=reply)

        # 2. Find the facts. A short follow-up ("uski price?") is searched together with the question before it.
        history = session["turns"]
        query = checked.text
        if history and len(query.split()) <= 5:
            query = f"{history[-1]['question']} {query}"
        records = s.search.search(query, s.settings.search_top_k, s.settings.search_min_score)

        # 3. Let the LLM write the answer from those facts.
        messages = build_messages(checked.text, s.search.menu_overview(), records, history, language,
                                  s.settings.bot_name, s.settings.restaurant_name)
        try:
            reply = check_output(s.llm.answer(messages))
        except LLMError as exc:
            logger.error("LLM error: %s", exc)
            raise HTTPException(503, SORRY[language]) from exc

        # 4. Remember the turn for the next question.
        s.sessions.add_turn(session["_id"], checked.text, reply, language)
        s.chat_log.add(checked.text, reply, language, blocked=False)
        return ChatResponse(session_id=session["_id"], reply=reply, language=language,
                            sources=[r["title"] for r in records])

    @app.get("/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    admin_password = (services.settings if services else load_settings()).admin_password
    if admin_password:
        app.include_router(create_admin_router(admin_password))
    else:
        logger.warning("ADMIN_PASSWORD is not set: the admin panel at /admin is switched off.")

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
    return app


app = create_app()
