"""The loader: data/*.xlsx -> text -> embeddings -> MongoDB.

    python src/load_excel.py            load (safe to run again: only changed rows are embedded again)
    python src/load_excel.py --dry-run  show what would be stored, without MongoDB or the model
"""

import argparse

from config import DATA_DIR, MODEL_CACHE_DIR, load_settings
from database import DataStore, connect
from embeddings import Embedder
from excel_reader import read_folder
from text_processor import build_records, content_hash


def load(records: list[dict], store: DataStore, model: str, make_embedder) -> dict:
    """`make_embedder` is only called when something changed, so an unchanged file loads instantly."""
    stored = store.stored_hashes()
    for record in records:
        record["content_hash"] = content_hash(record["content"], model)
        record["embedding_model"] = model

    changed = [r for r in records if stored.get(r["_id"]) != r["content_hash"]]
    if changed:
        vectors = make_embedder().embed([r["content"] for r in changed])
        for record, vector in zip(changed, vectors, strict=True):
            record["embedding"] = vector

    store.upsert(records)
    hidden = store.hide_missing([r["_id"] for r in records])
    return {"records": len(records), "embedded": len(changed), "unchanged": len(records) - len(changed),
            "hidden": hidden}


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the Excel files in data/ into MongoDB.")
    parser.add_argument("--dry-run", action="store_true", help="print the texts, store nothing")
    args = parser.parse_args()

    records = build_records(read_folder(DATA_DIR))
    if not records:
        raise SystemExit(f"No data found in {DATA_DIR}")

    if args.dry_run:
        for record in records:
            print(f"--- [{record['kind']}]\n{record['content']}")
        print(f"\n{len(records)} records (dry run: nothing was stored)")
        return

    settings = load_settings()
    client = connect(settings.mongodb_uri)
    store = DataStore(client[settings.database][settings.data_collection])
    print(f"Loading {len(records)} records (the first run downloads the embedding model)...")
    summary = load(records, store, settings.embedding_model,
                   lambda: Embedder(settings.embedding_model, str(MODEL_CACHE_DIR)))
    print("Done: " + ", ".join(f"{value} {name}" for name, value in summary.items()))


if __name__ == "__main__":
    main()
