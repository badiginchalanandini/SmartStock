"""
database.py – MongoDB async connection with smart local fallback.

If MongoDB is running at MONGODB_URL, all collections use live Motor.
If not, SmartStock uses a persistent file-based store:
  - Small collections (products, stores, prediction_history, etc.) → single JSON file
  - Large imported collections (product_stats, restock_summary, etc.) → separate JSON files
    per collection under backend/data/collections/
This avoids loading 10MB+ into memory on every small write.
"""

import os
import json
import re
import copy
import asyncio
import logging
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

logger = logging.getLogger(__name__)

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
MONGODB_DB  = os.getenv("MONGODB_DB",  "smartstock")
DATA_DIR    = Path(__file__).parent.parent / "data"
LOCAL_DB_FILE   = DATA_DIR / "smartstock_db.json"
COLLECTIONS_DIR = DATA_DIR / "collections"

# Collections that are large (imported from parquet) — stored separately
_LARGE_COLLECTIONS = {
    "products",           # 865 dataset products
    "stores",             # 898 stores
    "product_stats",      # 865 per-product aggregates with daily_series
    "restock_summary",    # 865 restock summaries
    "test_pred_summary",  # 865 test prediction summaries
}

client          = None
_db_instance    = None
_is_mongo_connected = False


# ─────────────────────────────────────────────────────────────────────────────
# Async cursor
# ─────────────────────────────────────────────────────────────────────────────
class _AsyncCursor:
    def __init__(self, docs: List[Dict], projection: Optional[Dict] = None):
        self._docs = [copy.deepcopy(d) for d in docs]
        if projection:
            self._apply_projection(projection)
        self._index = 0

    def _apply_projection(self, proj: Dict):
        inc_id = proj.get("_id", 1) != 0
        includes = [k for k, v in proj.items() if k != "_id" and v == 1]
        projected = []
        for d in self._docs:
            if includes:
                nd = {k: d[k] for k in includes if k in d}
                if inc_id and "_id" in d:
                    nd["_id"] = d["_id"]
            else:
                nd = {k: v for k, v in d.items() if proj.get(k, 1) != 0}
            projected.append(nd)
        self._docs = projected

    def skip(self, n: int):
        self._docs = self._docs[n:]
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n] if n > 0 else self._docs
        return self

    def sort(self, key_or_list, direction=1):
        if isinstance(key_or_list, str):
            key, rev = key_or_list, (direction == -1)
        elif isinstance(key_or_list, list) and key_or_list:
            key, rev = key_or_list[0][0], (key_or_list[0][1] == -1)
        else:
            return self
        def _k(d):
            v = d.get(key)
            if v is None: return ""
            if isinstance(v, (int, float)): return v
            return str(v).lower()
        self._docs.sort(key=_k, reverse=rev)
        return self

    async def to_list(self, length: Optional[int] = None) -> List[Dict]:
        if length is not None:
            return [copy.deepcopy(d) for d in self._docs[:length]]
        return [copy.deepcopy(d) for d in self._docs]

    def __aiter__(self):
        self._index = 0
        return self

    async def __anext__(self):
        if self._index < len(self._docs):
            item = copy.deepcopy(self._docs[self._index])
            self._index += 1
            return item
        raise StopAsyncIteration


# ─────────────────────────────────────────────────────────────────────────────
# Local collection
# ─────────────────────────────────────────────────────────────────────────────
class _LocalCollection:
    def __init__(self, name: str, parent: "_LocalDatabase"):
        self.name   = name
        self.parent = parent

    def _matches(self, doc: Dict, query: Dict) -> bool:
        if not query:
            return True
        for k, v in query.items():
            if k == "$or" and isinstance(v, list):
                if not any(self._matches(doc, cond) for cond in v):
                    return False
            elif isinstance(v, dict):
                field_val = doc.get(k)
                if "$regex" in v:
                    pattern  = v["$regex"]
                    flags    = re.IGNORECASE if v.get("$options") == "i" else 0
                    if not re.search(pattern, str(field_val or ""), flags):
                        return False
                if "$nin" in v:
                    if field_val in v["$nin"]:
                        return False
                if "$in" in v:
                    if field_val not in v["$in"]:
                        return False
                if "$gt" in v:
                    if not (field_val is not None and field_val > v["$gt"]):
                        return False
                if "$gte" in v:
                    if not (field_val is not None and field_val >= v["$gte"]):
                        return False
                if "$lt" in v:
                    if not (field_val is not None and field_val < v["$lt"]):
                        return False
                if "$lte" in v:
                    if not (field_val is not None and field_val <= v["$lte"]):
                        return False
                if "$ne" in v:
                    if field_val == v["$ne"]:
                        return False
                if "$exists" in v:
                    exists = k in doc
                    if v["$exists"] and not exists:
                        return False
                    if not v["$exists"] and exists:
                        return False
            else:
                if doc.get(k) != v:
                    return False
        return True

    def _get_docs(self) -> List[Dict]:
        return self.parent._get_collection_data(self.name)

    async def count_documents(self, query: Dict) -> int:
        return sum(1 for d in self._get_docs() if self._matches(d, query))

    def find(self, query: Optional[Dict] = None, projection: Optional[Dict] = None):
        q = query or {}
        matched = [d for d in self._get_docs() if self._matches(d, q)]
        return _AsyncCursor(matched, projection)

    async def find_one(self, query: Dict, projection: Optional[Dict] = None) -> Optional[Dict]:
        for d in self._get_docs():
            if self._matches(d, query):
                cur = _AsyncCursor([d], projection)
                res = await cur.to_list(1)
                return res[0] if res else None
        return None

    async def insert_one(self, doc: Dict):
        class R:
            def __init__(self, iid): self.inserted_id = iid
        dc = copy.deepcopy(doc)
        if "_id" not in dc:
            dc["_id"] = str(len(self._get_docs()) + 1)
        self.parent._get_collection_data(self.name).append(dc)
        self.parent.save(self.name)
        return R(dc["_id"])

    async def insert_many(self, docs: List[Dict]):
        class R:
            def __init__(self, ids): self.inserted_ids = ids
        ids = []
        col = self.parent._get_collection_data(self.name)
        for i, d in enumerate(docs):
            dc = copy.deepcopy(d)
            if "_id" not in dc:
                dc["_id"] = str(len(col) + i + 1)
            col.append(dc)
            ids.append(dc["_id"])
        self.parent.save(self.name)
        return R(ids)

    async def update_one(self, query: Dict, update: Dict):
        class R:
            def __init__(self, m, mod): self.matched_count = m; self.modified_count = mod
        for d in self._get_docs():
            if self._matches(d, query):
                for k, v in update.get("$set", {}).items():
                    d[k] = copy.deepcopy(v)
                self.parent.save(self.name)
                return R(1, 1)
        return R(0, 0)

    async def update_many(self, query: Dict, update: Dict):
        class R:
            def __init__(self, m, mod): self.matched_count = m; self.modified_count = mod
        matched = modified = 0
        for d in self._get_docs():
            if self._matches(d, query):
                matched += 1
                for k, v in update.get("$set", {}).items():
                    d[k] = copy.deepcopy(v)
                modified += 1
        if modified:
            self.parent.save(self.name)
        return R(matched, modified)

    async def delete_one(self, query: Dict):
        class R:
            def __init__(self, c): self.deleted_count = c
        col = self._get_docs()
        for idx, d in enumerate(col):
            if self._matches(d, query):
                col.pop(idx)
                self.parent.save(self.name)
                return R(1)
        return R(0)

    async def delete_many(self, query: Dict):
        class R:
            def __init__(self, c): self.deleted_count = c
        col = self._get_docs()
        before = len(col)
        self.parent.data[self.name] = [d for d in col if not self._matches(d, query)]
        # Also update large-collection cache
        if self.name in self.parent._large_cache:
            self.parent._large_cache[self.name] = [
                d for d in self.parent._large_cache[self.name]
                if not self._matches(d, query)
            ]
        self.parent.save(self.name)
        return R(before - len(self.parent._get_collection_data(self.name)))

    async def create_index(self, *args, **kwargs):
        return "ok"

    def aggregate(self, pipeline: List[Dict]):
        docs = list(self._get_docs())
        for stage in pipeline:
            if "$group" in stage:
                spec = stage["$group"]
                gk   = spec["_id"]
                field = gk.lstrip("$") if isinstance(gk, str) and gk.startswith("$") else gk
                groups: Dict[Any, List] = {}
                for d in docs:
                    val = d.get(field)
                    if val is not None:
                        groups.setdefault(val, []).append(d)
                docs = [{"_id": k} for k in sorted(groups.keys())]
            elif "$sort" in stage:
                for k, order in stage["$sort"].items():
                    docs.sort(key=lambda d: d.get(k, ""), reverse=(order == -1))
            elif "$limit" in stage:
                docs = docs[:stage["$limit"]]
            elif "$match" in stage:
                docs = [d for d in docs if self._matches(d, stage["$match"])]
        return _AsyncCursor(docs)


# ─────────────────────────────────────────────────────────────────────────────
# Local database
# ─────────────────────────────────────────────────────────────────────────────
class _LocalDatabase:
    """
    Persistent local database with two storage tiers:
      - Small collections: single smartstock_db.json
      - Large collections: separate files under data/collections/<name>.json
    """

    def __init__(self, filepath: Path):
        self.filepath   = filepath
        self._large_cache: Dict[str, List[Dict]] = {}
        # small-collection data lives here
        self.data: Dict[str, List[Dict]] = {
            "products": [],
            "stores": [],
            "inventory": [],
            "predictions": [],
            "restocking_recommendations": [],
            "prediction_history": [],
            "alerts": [],
            "settings": [],
        }
        self._load_small()

    def _load_small(self):
        if self.filepath.exists():
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                # Only keep keys that belong to small collections
                for k in list(self.data.keys()):
                    if k in loaded:
                        self.data[k] = loaded[k]
                logger.info("Loaded local store: %d products, %d stores",
                            len(self.data.get("products", [])),
                            len(self.data.get("stores", [])))
            except Exception as e:
                logger.warning("Could not read %s: %s", self.filepath, e)

    def _large_file(self, name: str) -> Path:
        COLLECTIONS_DIR.mkdir(parents=True, exist_ok=True)
        return COLLECTIONS_DIR / f"{name}.json"

    def _load_large(self, name: str) -> List[Dict]:
        if name in self._large_cache:
            return self._large_cache[name]
        p = self._large_file(name)
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    self._large_cache[name] = json.load(f)
                logger.info("Loaded large collection %s: %d docs", name, len(self._large_cache[name]))
            except Exception as e:
                logger.warning("Could not read %s: %s", p, e)
                self._large_cache[name] = []
        else:
            self._large_cache[name] = []
        return self._large_cache[name]

    def _get_collection_data(self, name: str) -> List[Dict]:
        if name in _LARGE_COLLECTIONS:
            return self._load_large(name)
        return self.data.setdefault(name, [])

    def save(self, collection_name: str = None):
        """Save the appropriate storage tier."""
        if collection_name in _LARGE_COLLECTIONS:
            self._save_large(collection_name)
        else:
            self._save_small()

    def _save_small(self):
        try:
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, default=str)
        except Exception as e:
            logger.error("Failed to save small DB: %s", e)

    def _save_large(self, name: str):
        try:
            p = self._large_file(name)
            data = self._large_cache.get(name, [])
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, default=str)
            logger.debug("Saved large collection %s: %d docs", name, len(data))
        except Exception as e:
            logger.error("Failed to save large collection %s: %s", name, e)

    def __getitem__(self, name: str) -> _LocalCollection:
        return _LocalCollection(name, self)

    def __getattr__(self, name: str) -> _LocalCollection:
        if name.startswith("_") or name in ("filepath", "data"):
            raise AttributeError(name)
        return _LocalCollection(name, self)


# ─────────────────────────────────────────────────────────────────────────────
# Connection management
# ─────────────────────────────────────────────────────────────────────────────
async def connect_db():
    global client, _db_instance, _is_mongo_connected
    try:
        from motor.motor_asyncio import AsyncIOMotorClient
        logger.info("Connecting to MongoDB at %s (timeout 1.5s) …", MONGODB_URL)
        test_client = AsyncIOMotorClient(MONGODB_URL, serverSelectionTimeoutMS=1500)
        await asyncio.wait_for(test_client.admin.command("ping"), timeout=1.8)
        client = test_client
        _db_instance = client[MONGODB_DB]
        _is_mongo_connected = True
        logger.info("Connected to MongoDB '%s' ✓", MONGODB_DB)
    except Exception as exc:
        logger.warning(
            "MongoDB not reachable (%s). Using local file store at %s.",
            type(exc).__name__, DATA_DIR
        )
        _is_mongo_connected = False
        _db_instance = _LocalDatabase(LOCAL_DB_FILE)


async def close_db():
    global client
    if client:
        client.close()


def get_db():
    global _db_instance
    if _db_instance is None:
        _db_instance = _LocalDatabase(LOCAL_DB_FILE)
    return _db_instance


def is_mongo_connected() -> bool:
    return _is_mongo_connected
