"""The admin panel's API: log in with one password, then mark dishes sold out, edit them and read the chat log.

    GET   /admin                    the admin page (it shows the login form until you are logged in)
    POST  /admin/api/login          {"password": "..."} -> sets the session cookie
    POST  /admin/api/logout
    GET   /admin/api/menu           every dish
    PATCH /admin/api/menu/{id}      {"sold_out": true} and/or {"price": 450, "description": "..."}
    GET   /admin/api/chats          recent questions and replies, newest first

Logged-in sessions live in memory: restarting the API logs everyone out. That is fine for one small server.
"""

import hmac
import secrets
import time
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from config import WEB_DIR
from text_processor import build_menu_text, content_hash

COOKIE = "admin_session"
SESSION_SECONDS = 8 * 3600
MAX_FAILURES = 5  # wrong passwords in a row from one address...
LOCK_SECONDS = 15 * 60  # ...lock that address out for this long


class Login(BaseModel):
    password: str = Field(max_length=200)


class DishUpdate(BaseModel):
    sold_out: bool | None = None
    price: int | None = Field(default=None, gt=0, le=1_000_000)
    description: str | None = Field(default=None, max_length=500)


class Dish(BaseModel):
    id: str
    name: str
    category: str | None
    price: int | None
    description: str | None
    sizes: list[dict]
    sold_out: bool


class ChatEntry(BaseModel):
    created_at: datetime
    question: str
    reply: str
    language: str
    blocked: bool


def _dish(doc: dict) -> Dish:
    item = doc["data"]
    return Dish(id=doc["_id"], name=item["name"], category=item.get("category"), price=item.get("price"),
                description=item.get("description"), sizes=item.get("sizes") or [],
                sold_out=bool(doc.get("sold_out")))


def create_admin_router(password: str) -> APIRouter:
    if not password:
        raise ValueError("ADMIN_PASSWORD is not set")
    sessions: dict[str, float] = {}  # token -> expiry time
    failures: dict[str, tuple[int, float]] = {}  # client address -> (wrong attempts, time of the last one)

    def require_admin(request: Request) -> None:
        token = request.cookies.get(COOKIE, "")
        if sessions.get(token, 0) < time.time():
            sessions.pop(token, None)
            raise HTTPException(401, "Please log in.")

    router = APIRouter(prefix="/admin")
    private = APIRouter(dependencies=[Depends(require_admin)])

    @router.get("", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(WEB_DIR / "admin.html")

    @router.post("/api/login")
    def login(body: Login, request: Request, response: Response) -> dict:
        client = request.client.host if request.client else "unknown"
        count, last = failures.get(client, (0, 0.0))
        if count >= MAX_FAILURES and time.time() - last < LOCK_SECONDS:
            raise HTTPException(429, "Too many wrong passwords. Try again in 15 minutes.")
        if not hmac.compare_digest(body.password.encode(), password.encode()):
            failures[client] = (count + 1 if time.time() - last < LOCK_SECONDS else 1, time.time())
            raise HTTPException(401, "Wrong password.")
        failures.pop(client, None)
        for old in [t for t, expiry in sessions.items() if expiry < time.time()]:
            del sessions[old]
        token = secrets.token_urlsafe(32)
        sessions[token] = time.time() + SESSION_SECONDS
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, path="/admin", httponly=True,
                            samesite="strict", secure=request.url.scheme == "https")
        return {"ok": True}

    @router.post("/api/logout")
    def logout(request: Request, response: Response) -> dict:
        sessions.pop(request.cookies.get(COOKIE, ""), None)
        response.delete_cookie(COOKIE, path="/admin", httponly=True, samesite="strict")
        return {"ok": True}

    @private.get("/api/menu")
    def menu(request: Request) -> list[Dish]:
        return [_dish(doc) for doc in request.app.state.services.menu.menu_items()]

    @private.patch("/api/menu/{dish_id}")
    def update(body: DishUpdate, request: Request, dish_id: str = Path(pattern=r"^[0-9a-f]{32}$")) -> Dish:
        s = request.app.state.services
        doc = s.menu.get(dish_id)
        if doc is None:
            raise HTTPException(404, "Dish not found.")
        changes = {}
        if body.sold_out is not None:
            changes["sold_out"] = body.sold_out
        if body.price is not None or body.description is not None:
            item = dict(doc["data"])
            if body.price is not None:
                if item.get("sizes"):
                    raise HTTPException(400, "This dish has sizes: change their prices in the Excel file.")
                item["price"] = body.price
            if body.description is not None:
                item["description"] = body.description.strip() or None
            # The dish's text changed, so its embedding must change too, or the search would find the old text.
            content = build_menu_text(item)
            changes |= {"data": item, "content": content, "content_hash": content_hash(content, s.search.model),
                        "embedding": s.search.embed_document(content)}
        if changes:
            s.menu.update(dish_id, changes)
            s.search.refresh()  # the chatbot uses the change from the next question on
        return _dish(doc | changes)

    @private.get("/api/chats")
    def chats(request: Request, limit: int = Query(100, ge=1, le=500)) -> list[ChatEntry]:
        return request.app.state.services.chat_log.recent(limit)

    router.include_router(private)
    return router
