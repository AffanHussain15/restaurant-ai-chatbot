"""Short conversation memory, so "uski price?" after "chicken karahi hai?" makes sense.

Each chat is one MongoDB document with its last few turns. MongoDB deletes it by itself after a day without
messages (a TTL index on `updated_at`).
"""

import uuid
from datetime import datetime, timezone


class SessionStore:
    def __init__(self, collection, max_turns: int, ttl_hours: int):
        self._col = collection
        self._max_turns = max_turns
        self._col.create_index("updated_at", expireAfterSeconds=ttl_hours * 3600)

    def get_or_create(self, session_id: str | None) -> dict:
        session = self._col.find_one({"_id": session_id}) if session_id else None
        if session is None:  # a new chat, or one that has expired
            session = {"_id": uuid.uuid4().hex, "turns": [], "language": None,
                       "updated_at": datetime.now(timezone.utc)}
            self._col.insert_one(session)
        return session

    def add_turn(self, session_id: str, question: str, answer: str, language: str) -> None:
        self._col.update_one({"_id": session_id}, {
            "$push": {"turns": {"$each": [{"question": question, "answer": answer}], "$slice": -self._max_turns}},
            "$set": {"language": language, "updated_at": datetime.now(timezone.utc)},
        })
