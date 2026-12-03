"""Remove records that can't work from the Mongo collection.

  python cleanup_mongo.py          # dry run: only lists what would be deleted
  python cleanup_mongo.py --yes    # actually deletes

Deletes: image/song records whose file is not in backend/images or backend/audio,
plus these test leftovers: t.txt, test-doc.txt, rag_test.txt, tone.wav.
Re-upload any song or image you still want through the app."""
import os
import sys
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()
HERE = os.path.dirname(os.path.abspath(__file__))
JUNK = {"t.txt", "test-doc.txt", "rag_test.txt", "tone.wav"}

col = MongoClient(os.getenv("MONGODB_URI"))[os.getenv("MONGODB_DB", "rag_demo")][
    os.getenv("MONGODB_COLLECTION", "chunks")
]

ids = []
for d in col.find({}, {"type": 1, "source": 1}):
    kind, name = d.get("type"), d.get("source", "")
    folder = {"image": "images", "audio": "audio"}.get(kind)
    file_missing = folder and not os.path.isfile(os.path.join(HERE, folder, name))
    if file_missing or name in JUNK:
        ids.append(d["_id"])
        print(("DELETE " if "--yes" in sys.argv else "would delete ") + f"{kind}: {name}")

if "--yes" in sys.argv:
    print(f"Deleted {col.delete_many({'_id': {'$in': ids}}).deleted_count} record(s).")
else:
    print(f"\n{len(ids)} record(s) listed. Run with --yes to delete them.")
