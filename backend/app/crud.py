"""
crud.py – Database operations for MongoDB collections (products, inventory, predictions,
restocking_recommendations, prediction_history).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

def _now():
    return datetime.now(timezone.utc)


def _compute_stock_status(stock: int, reorder_point: int = 20) -> str:
    if stock <= 0:
        return "Out of Stock"
    if stock <= reorder_point:
        return "Low Stock"
    return "In Stock"


def _compute_demand_risk(stockout_freq: int, days_cover: float) -> str:
    if stockout_freq >= 30 or days_cover < 1.5:
        return "High"
    if stockout_freq >= 15 or days_cover < 4.0:
        return "Medium"
    return "Low"


# ── Products Collection ───────────────────────────────────────────────────────
async def get_all_products(
    db,
    search: str = "",
    category: str = "",
    store: str = "",
    stock_status: str = "",
    demand_risk: str = "",
    sort_by: str = "name",
    sort_order: str = "asc",
    page: int = 1,
    limit: int = 50,
):
    query: Dict[str, Any] = {}

    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"product_id": {"$regex": search, "$options": "i"}},
            {"category": {"$regex": search, "$options": "i"}},
        ]
    if category and category != "All":
        query["category"] = category
    if store and store != "All":
        query["store_id"] = store

    # Fetch matching items
    all_matched = await db.products.find(query).to_list(length=10000)

    # Convert _id to string and ensure computed fields exist
    for item in all_matched:
        item["_id"] = str(item.get("_id", ""))
        stock = int(item.get("current_stock", 0))
        reorder = int(item.get("reorder_point", 20))
        item["stock_status"] = _compute_stock_status(stock, reorder)
        item.setdefault("demand_risk", "Low")

    # Filter in-memory for computed properties if requested
    if stock_status and stock_status != "All":
        all_matched = [item for item in all_matched if item.get("stock_status") == stock_status]
    if demand_risk and demand_risk != "All":
        all_matched = [item for item in all_matched if item.get("demand_risk") == demand_risk]

    # Sort
    reverse = sort_order.lower() in ("desc", "-1")
    if sort_by == "stock":
        all_matched.sort(key=lambda x: int(x.get("current_stock", 0)), reverse=reverse)
    elif sort_by == "price":
        all_matched.sort(key=lambda x: float(x.get("price", 0.0)), reverse=reverse)
    elif sort_by == "demand":
        all_matched.sort(key=lambda x: float(x.get("estimated", 0.0)), reverse=reverse)
    elif sort_by == "forecast":
        all_matched.sort(key=lambda x: float(x.get("forecast_7d", 0.0)), reverse=reverse)
    else:  # name
        all_matched.sort(key=lambda x: str(x.get("name", "")).lower(), reverse=reverse)

    total = len(all_matched)
    skip = (page - 1) * limit
    items = all_matched[skip:skip + limit]

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": max(1, (total + limit - 1) // limit),
    }


async def get_product_by_id(db, product_id: str) -> Optional[Dict[str, Any]]:
    item = await db.products.find_one({"product_id": product_id})
    if item:
        item["_id"] = str(item.get("_id", ""))
        stock = int(item.get("current_stock", 0))
        reorder = int(item.get("reorder_point", 20))
        item["stock_status"] = _compute_stock_status(stock, reorder)
    return item


async def create_product(db, data: Dict[str, Any]) -> Dict[str, Any]:
    count = await db.products.count_documents({})
    pid = f"P{200 + count}"
    while await db.products.find_one({"product_id": pid}):
        count += 1
        pid = f"P{200 + count}"

    now = _now()
    stock = int(data.get("current_stock", 0))
    reorder = int(data.get("reorder_point", 20))
    safety = int(data.get("safety_stock", 15))

    doc = {
        "product_id": pid,
        "name": data["name"].strip(),
        "category": data["category"].strip(),
        "store_id": data.get("store_id", "S01").strip(),
        "price": float(data.get("price", 0.0)),
        "current_stock": stock,
        "unit": data.get("unit", "units").strip() or "units",
        "description": data.get("description", "").strip(),
        "reorder_point": reorder,
        "safety_stock": safety,
        "status": "active",
        "stock_status": _compute_stock_status(stock, reorder),
        "demand_risk": "Low",
        "recorded": 0.0,
        "estimated": 0.0,
        "stockout_freq": 0,
        "forecast_7d": 0.0,
        "restock_status": "Low",
        "days_cover": 99.0,
        "created_at": now,
        "updated_at": now,
    }

    result = await db.products.insert_one(doc)
    doc["_id"] = str(getattr(result, "inserted_id", pid))

    # Also record in inventory collection
    await db.inventory.insert_one({
        "product_id": pid,
        "store_id": doc["store_id"],
        "stock_level": stock,
        "reorder_point": reorder,
        "safety_stock": safety,
        "last_updated": now,
    })

    return doc


async def update_product(db, product_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    update_data = {k: v for k, v in data.items() if v is not None}
    if not update_data:
        return await get_product_by_id(db, product_id)

    update_data["updated_at"] = _now()
    if "current_stock" in update_data:
        stock = int(update_data["current_stock"])
        reorder = int(update_data.get("reorder_point", 20))
        update_data["stock_status"] = _compute_stock_status(stock, reorder)

    result = await db.products.update_one({"product_id": product_id}, {"$set": update_data})
    if result.matched_count == 0:
        return None
    return await get_product_by_id(db, product_id)


async def delete_product(db, product_id: str) -> bool:
    res1 = await db.products.delete_one({"product_id": product_id})
    await db.inventory.delete_one({"product_id": product_id})
    return res1.deleted_count > 0


async def update_stock(db, product_id: str, quantity: int, reason: str = "manual_adjustment") -> bool:
    product = await get_product_by_id(db, product_id)
    if not product:
        return False

    old_stock = int(product.get("current_stock", 0))
    reorder = int(product.get("reorder_point", 20))
    now = _now()

    stock_status = _compute_stock_status(quantity, reorder)

    await db.products.update_one(
        {"product_id": product_id},
        {"$set": {
            "current_stock": quantity,
            "stock_status": stock_status,
            "updated_at": now
        }}
    )

    # Update inventory collection
    await db.inventory.update_one(
        {"product_id": product_id},
        {"$set": {"stock_level": quantity, "last_updated": now}}
    )

    # Record in history
    await db.prediction_history.insert_one({
        "event_type": "stock_adjustment",
        "product_id": product_id,
        "old_stock": old_stock,
        "new_stock": quantity,
        "difference": quantity - old_stock,
        "reason": reason,
        "timestamp": now,
    })

    return True


# ── Inventory & Prediction Logging ────────────────────────────────────────────
async def log_prediction_history(db, record: Dict[str, Any]):
    record["timestamp"] = _now()
    await db.prediction_history.insert_one(record)


async def save_restock_recommendations(db, rows: List[Dict[str, Any]]):
    now = _now()
    for r in rows:
        doc = copy_dict = dict(r)
        doc["calculated_at"] = now
        await db.restocking_recommendations.update_one(
            {"product_id": r["product_id"]},
            {"$set": doc}
        )


# ── Seed demo products ────────────────────────────────────────────────────────
async def seed_products_if_empty(db):
    count = await db.products.count_documents({})
    if count > 0:
        return

    from . import demo_data as dd
    docs = []
    now = _now()
    for p in dd.PRODUCTS:
        base = int(p["base"])
        stock = int(base * 1.8)
        price = round(float(base) * 0.05, 2)
        reorder = int(base * 0.3)
        docs.append({
            "product_id": p["product_id"],
            "name": p["name"],
            "category": p["category"],
            "store_id": p["store_id"],
            "price": price,
            "current_stock": stock,
            "unit": "units",
            "description": f"{p['name']} — {p['category']} fresh inventory at {p['store_id']}",
            "reorder_point": reorder,
            "safety_stock": int(base * 0.2),
            "status": "active",
            "stock_status": _compute_stock_status(stock, reorder),
            "demand_risk": "Low",
            "created_at": now,
            "updated_at": now,
        })

    if docs:
        await db.products.insert_many(docs)
        # Also seed inventory collection
        inv_docs = [{
            "product_id": d["product_id"],
            "store_id": d["store_id"],
            "stock_level": d["current_stock"],
            "reorder_point": d["reorder_point"],
            "safety_stock": d["safety_stock"],
            "last_updated": now,
        } for d in docs]
        await db.inventory.insert_many(inv_docs)

    await db.products.create_index("product_id", unique=True)
    await db.products.create_index("store_id")
    await db.products.create_index("category")
