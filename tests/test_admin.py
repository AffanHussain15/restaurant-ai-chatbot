"""The admin panel with in-memory fakes: no database, model or API key needed."""

import dataclasses
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api import Services, create_app
from config import load_settings

PASSWORD = "test-password-123"
BIRYANI = "a" * 32
KARAHI = "b" * 32


class FakeMenu:
    def __init__(self):
        self.docs = {
            BIRYANI: {"_id": BIRYANI, "kind": "menu_item", "content": "Menu item: Biryani",
                      "data": {"name": "Biryani", "category": "Pakistani", "price": 420, "sizes": [],
                               "description": "Rice with chicken"}},
            KARAHI: {"_id": KARAHI, "kind": "menu_item", "content": "Menu item: Karahi",
                     "data": {"name": "Karahi", "category": "Pakistani", "price": 1750, "description": None,
                              "sizes": [{"name": "Half", "price": 1750}, {"name": "Full", "price": 3150}]}},
        }

    def menu_items(self):
        return list(self.docs.values())

    def get(self, record_id):
        return self.docs.get(record_id)

    def update(self, record_id, changes):
        self.docs[record_id] |= changes


class FakeSearch:
    model = "fake-model"

    def __init__(self):
        self.refreshed = 0

    def refresh(self):
        self.refreshed += 1

    def embed_document(self, text):
        return [float(len(text))]


class FakeChatLog:
    def recent(self, limit):
        entries = [{"created_at": datetime(2026, 12, day, tzinfo=timezone.utc), "question": f"q{day}",
                    "reply": f"r{day}", "language": "en", "blocked": False} for day in (3, 2, 1)]
        return entries[:limit]


@pytest.fixture
def services():
    settings = dataclasses.replace(load_settings(), admin_password=PASSWORD)
    return Services(settings, FakeSearch(), None, None, menu=FakeMenu(), chat_log=FakeChatLog())


@pytest.fixture
def client(services):
    with TestClient(create_app(services)) as test_client:
        yield test_client


@pytest.fixture
def admin(client):
    assert client.post("/admin/api/login", json={"password": PASSWORD}).status_code == 200
    return client


# ---------------------------------------------------------------- login

def test_login_sets_a_safe_cookie(client):
    response = client.post("/admin/api/login", json={"password": PASSWORD})
    cookie = response.headers["set-cookie"].lower()
    assert response.status_code == 200
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/admin" in cookie


def test_wrong_password_is_refused(client):
    response = client.post("/admin/api/login", json={"password": "wrong"})
    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_too_many_wrong_passwords_lock_the_login(client):
    for _ in range(5):
        assert client.post("/admin/api/login", json={"password": "wrong"}).status_code == 401
    assert client.post("/admin/api/login", json={"password": PASSWORD}).status_code == 429  # even the right one


def test_logout_ends_the_session(admin):
    assert admin.get("/admin/api/menu").status_code == 200
    admin.post("/admin/api/logout")
    assert admin.get("/admin/api/menu").status_code == 401


def test_admin_is_off_without_a_password(services):
    services.settings = dataclasses.replace(services.settings, admin_password="")
    with TestClient(create_app(services)) as client:
        assert client.get("/admin").status_code == 404
        assert client.post("/admin/api/login", json={"password": ""}).status_code == 404


# ---------------------------------------------------------------- protected routes

@pytest.mark.parametrize("method, path", [
    ("GET", "/admin/api/menu"),
    ("PATCH", f"/admin/api/menu/{BIRYANI}"),
    ("GET", "/admin/api/chats"),
])
def test_routes_need_a_login(client, method, path):
    assert client.request(method, path, json={"sold_out": True}).status_code == 401


def test_a_made_up_cookie_is_refused(client):
    client.cookies.set("admin_session", "made-up", path="/admin")
    assert client.get("/admin/api/menu").status_code == 401


def test_the_page_itself_is_public(client):
    assert "Admin login" in client.get("/admin").text


# ---------------------------------------------------------------- menu

def test_menu_lists_the_dishes(admin):
    dishes = admin.get("/admin/api/menu").json()
    assert [d["name"] for d in dishes] == ["Biryani", "Karahi"]
    assert dishes[0] == {"id": BIRYANI, "name": "Biryani", "category": "Pakistani", "price": 420,
                         "description": "Rice with chicken", "sizes": [], "sold_out": False}


def test_sold_out_toggle(admin, services):
    response = admin.patch(f"/admin/api/menu/{BIRYANI}", json={"sold_out": True})
    assert response.json()["sold_out"] is True
    assert services.menu.docs[BIRYANI]["sold_out"] is True
    assert services.search.refreshed == 1  # the chatbot sees it at once
    admin.patch(f"/admin/api/menu/{BIRYANI}", json={"sold_out": False})
    assert services.menu.docs[BIRYANI]["sold_out"] is False
    assert "embedding" not in services.menu.docs[BIRYANI]  # a toggle doesn't need a new embedding


def test_price_and_description_edit_updates_the_chatbot_text(admin, services):
    response = admin.patch(f"/admin/api/menu/{BIRYANI}", json={"price": 450, "description": "  Spicy rice  "})
    assert response.status_code == 200
    assert response.json()["price"] == 450
    doc = services.menu.docs[BIRYANI]
    assert doc["data"]["description"] == "Spicy rice"
    assert "Price: Rs 450" in doc["content"] and "Description: Spicy rice" in doc["content"]
    assert doc["embedding"] == [float(len(doc["content"]))]  # embedded again
    assert services.search.refreshed == 1


@pytest.mark.parametrize("body", [{"price": 0}, {"price": -5}, {"price": "abc"}, {"price": 10_000_000},
                                  {"description": "x" * 501}])
def test_invalid_edits_are_refused(admin, services, body):
    assert admin.patch(f"/admin/api/menu/{BIRYANI}", json=body).status_code == 422
    assert services.menu.docs[BIRYANI]["data"]["price"] == 420


def test_dish_with_sizes_keeps_its_price(admin):
    response = admin.patch(f"/admin/api/menu/{KARAHI}", json={"price": 2000})
    assert response.status_code == 400
    assert "sizes" in response.json()["detail"]


def test_unknown_dish(admin):
    assert admin.patch(f"/admin/api/menu/{'c' * 32}", json={"sold_out": True}).status_code == 404
    assert admin.patch("/admin/api/menu/not-an-id", json={"sold_out": True}).status_code == 422


# ---------------------------------------------------------------- chat log

def test_chat_log_newest_first(admin):
    chats = admin.get("/admin/api/chats").json()
    assert [c["question"] for c in chats] == ["q3", "q2", "q1"]
    assert chats[0]["reply"] == "r3"
    assert len(admin.get("/admin/api/chats?limit=1").json()) == 1
    assert admin.get("/admin/api/chats?limit=0").status_code == 422


def test_chat_log_store_keeps_entries_for_seven_days():
    from chat_log import ChatLog

    class FakeCollection:
        def __init__(self):
            self.index, self.docs, self.query = None, [], []

        def create_index(self, key, expireAfterSeconds):
            self.index = (key, expireAfterSeconds)

        def insert_one(self, doc):
            self.docs.append(doc)

        def find(self, *args):
            return self

        def sort(self, key, direction):
            self.query.append(("sort", key, direction))
            return self

        def limit(self, n):
            self.query.append(("limit", n))
            return self.docs[:n]

    collection = FakeCollection()
    log = ChatLog(collection, keep_days=7)
    log.add("Biryani?", "Rs 420.", "en", blocked=False)
    assert collection.index == ("created_at", 7 * 24 * 3600)
    assert collection.docs[0]["question"] == "Biryani?" and "created_at" in collection.docs[0]
    log.recent(50)
    assert collection.query == [("sort", "created_at", -1), ("limit", 50)]
