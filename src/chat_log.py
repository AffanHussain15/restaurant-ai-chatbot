"""The admin's read-only chat log: each customer question with Zara's reply.

MongoDB deletes every entry by itself after a few days (a TTL index on `created_at`). No session id or other
customer detail is stored, only the text of the conversation.
"""

from datetime import datetime, timezone


class ChatLog:
    def __init__(self, collection, keep_days: int):
        self._col = collection
        self._col.create_index("created_at", expireAfterSeconds=keep_days * 24 * 3600)

    def add(self, question: str, reply: str, language: str, blocked: bool) -> None:
        self._col.insert_one({"question": question, "reply": reply, "language": language, "blocked": blocked,
                              "created_at": datetime.now(timezone.utc)})

    def recent(self, limit: int) -> list[dict]:
        """Newest first."""
        return list(self._col.find({}, {"_id": 0}).sort("created_at", -1).limit(limit))
