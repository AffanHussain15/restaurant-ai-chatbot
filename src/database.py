"""Every MongoDB query of the loader and the search is in this file."""

import certifi
from pymongo import MongoClient, UpdateOne


def connect(uri: str) -> MongoClient:
    if not uri:
        raise SystemExit("MONGODB_URI is not set. Copy .env.example to .env and fill it in (see README.md).")
    options = {"serverSelectionTimeoutMS": 10_000}
    if uri.startswith("mongodb+srv://"):  # Atlas uses TLS: give Python an up-to-date certificate list
        options["tlsCAFile"] = certifi.where()
    client = MongoClient(uri, **options)
    client.admin.command("ping")
    return client


class DataStore:
    """The restaurant's data: one document per dish or information row, with its text and its embedding."""

    def __init__(self, collection):
        self._col = collection

    def stored_hashes(self) -> dict[str, str]:
        return {doc["_id"]: doc.get("content_hash") for doc in self._col.find({}, {"content_hash": 1})}

    def upsert(self, records: list[dict]) -> None:
        """Insert new records and update existing ones (matched by _id)."""
        self._col.bulk_write([
            UpdateOne({"_id": r["_id"]}, {"$set": {k: v for k, v in r.items() if k != "_id"} | {"active": True}},
                      upsert=True)
            for r in records
        ])

    def hide_missing(self, current_ids: list[str]) -> int:
        """Rows removed from the Excel file are hidden from the chatbot, not deleted."""
        result = self._col.update_many({"_id": {"$nin": current_ids}, "active": True}, {"$set": {"active": False}})
        return result.modified_count

    def load_active(self, model: str) -> list[dict]:
        """Vectors of different models can't be compared, so only this model's documents are returned."""
        return list(self._col.find({"active": True, "embedding_model": model}))

    # The admin panel's queries.
    def menu_items(self) -> list[dict]:
        return list(self._col.find({"kind": "menu_item", "active": True}, {"embedding": 0}).sort("title", 1))

    def get(self, record_id: str) -> dict | None:
        return self._col.find_one({"_id": record_id, "kind": "menu_item", "active": True}, {"embedding": 0})

    def update(self, record_id: str, changes: dict) -> None:
        self._col.update_one({"_id": record_id}, {"$set": changes})
