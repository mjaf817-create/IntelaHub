import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.vector_store import get_collection
from app.utils.chunking import KNOWN_GENRES, genre_flags


def migrate():
    collection = get_collection()
    total = collection.count()
    if total == 0:
        print("Collection is empty — nothing to migrate.")
        return

    print(f"Fetching {total} documents…")
    raw = collection.get(include=["metadatas"])
    ids = raw["ids"]
    metas = raw["metadatas"]

    to_update_ids = []
    to_update_metas = []

    already_done = 0
    for doc_id, meta in zip(ids, metas):
        # Skip docs that already have genre flags
        if f"genre_{KNOWN_GENRES[0].replace(' ', '_')}" in meta:
            already_done += 1
            continue

        genres_raw = meta.get("genres", "")
        genres_lower = [g for g in genres_raw.split("|") if g]
        flags = genre_flags(genres_lower)

        updated_meta = {**meta, **flags}
        to_update_ids.append(doc_id)
        to_update_metas.append(updated_meta)

    if already_done:
        print(f"  {already_done} documents already have genre flags — skipping.")

    if not to_update_ids:
        print("All documents are up to date.")
        return

    print(f"Updating {len(to_update_ids)} documents (batch size 500)…")
    batch_size = 500
    for start in range(0, len(to_update_ids), batch_size):
        batch_ids = to_update_ids[start : start + batch_size]
        batch_metas = to_update_metas[start : start + batch_size]
        collection.update(ids=batch_ids, metadatas=batch_metas)
        print(f"  Updated {min(start + batch_size, len(to_update_ids))}/{len(to_update_ids)}")

    print("Migration complete.")


if __name__ == "__main__":
    migrate()
