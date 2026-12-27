"""
product_names.py – Product name catalogue service for SmartStock.

The FreshRetailNet-50K dataset contains NO product names — only anonymous integer
IDs.  This module provides:

  1. An editable mapping stored in the ``product_names`` collection:
       product_id  →  custom name assigned by an admin
  2. INFERRED category labels for the 32 first_category_id values (0-31).
       These are estimates derived from the product-count distribution in the
       dataset.  They are clearly marked as INFERRED and NOT official.
  3. Human-readable labels for the 7 management_group_id values (Store Group A–G)
       and 18 city_id values (City 1–18).
  4. Async helper functions that the API layer can call directly.

Storage schema (``product_names`` collection)
---------------------------------------------
{
    "product_id":      "prod_42",      # e.g. "prod_<integer id>"
    "custom_name":     "...",          # admin-assigned display name
    "category_label":  "...",          # optional free-text category tag
    "description":     "...",          # optional free-text note
    "updated_at":      "2024-…Z"       # ISO 8601 UTC
}
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Static label tables
# ─────────────────────────────────────────────────────────────────────────────

# These are INFERRED labels based on category size distribution in FreshRetailNet-50K.
# They are NOT official dataset category names.  The original dataset uses integer IDs only.
INFERRED_CAT1_LABELS: Dict[int, str] = {
    0:  "Processed Foods",
    1:  "Specialty Items",
    2:  "Condiments",
    3:  "Beverages",
    4:  "Fresh Produce",        # largest: 95 products
    5:  "Dairy & Eggs",         # 64 products
    6:  "Frozen Foods",
    7:  "Bakery",               # 44 products
    8:  "Snacks",               # 44 products
    9:  "Organic",
    10: "Meat & Seafood",       # 48 products
    11: "Personal Care",
    12: "Household",
    13: "Baby Products",
    14: "Health",
    15: "Beverages-Cold",       # 24 products
    16: "Packaged Goods",       # 90 products — 2nd largest
    17: "Deli",
    18: "Canned & Jarred",      # 48 products
    19: "Alcohol",
    20: "Staples & Grains",     # 75 products — 3rd largest
    21: "Ready Meals",          # 62 products
    22: "Confectionery",        # 18 products
    23: "Pet Food",
    24: "Cleaning",             # 43 products
    25: "Paper & Tissue",
    26: "Vitamins",
    27: "Chilled Ready Meals",  # 21 products
    28: "Toiletries",           # 34 products
    29: "Stationery",
    30: "Seasonal",             # 15 products
    31: "Misc Grocery",         # 31 products
}

CAT1_LABEL_WARNING: str = (
    "INFERRED: Category labels are estimated from product count distributions. "
    "The original FreshRetailNet-50K dataset uses anonymous integer IDs only."
)

# Management group labels (0-6 → Store Group A–G)
MGMT_GROUP_LABELS: Dict[int, str] = {i: f"Store Group {chr(65 + i)}" for i in range(7)}

# City labels (0-17 → City 1–18)
CITY_LABELS: Dict[int, str] = {i: f"City {i + 1}" for i in range(18)}


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _now_iso() -> str:
    """Return the current UTC time as an ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat()


def _validate_product_id(product_id: str) -> bool:
    """
    Accept IDs in the forms used by this codebase:
      - "prod_<int>"  (dataset products from data_import.py)
      - "P<int>"      (user-created products from crud.py)
    """
    return bool(re.fullmatch(r"prod_\d+|P\d+", product_id.strip()))


def _fallback_name(product: Dict[str, Any]) -> str:
    """
    Build a human-readable fallback for a product that has no custom or dataset name.
    Format: "Product <N> (Cat <cat_id>)"
    """
    pid_int = product.get("product_id_int")
    if pid_int is not None:
        label_num = pid_int
    else:
        # Try to extract the integer from "prod_N"
        raw = str(product.get("product_id", ""))
        m = re.search(r"\d+", raw)
        label_num = m.group() if m else raw

    cat = product.get("category_id", "?")
    return f"Product {label_num} (Cat {cat})"


# ─────────────────────────────────────────────────────────────────────────────
# Public async API
# ─────────────────────────────────────────────────────────────────────────────

async def get_product_display_name(db, product_id: str) -> str:
    """
    Return the best available display name for a product.

    Priority
    --------
    1. User-assigned name stored in the ``product_names`` collection.
    2. The product's own ``name`` or ``label`` field (set at import time).
    3. Fallback synthesised from dataset integer ID and category:
       "Product <N> (Cat <cat_id>)".

    This function never invents or fabricates names — every string it returns
    is either user-supplied or derived mechanically from the product record.

    Parameters
    ----------
    db:         The database instance (Motor or _LocalDatabase).
    product_id: Canonical product ID string, e.g. "prod_42".

    Returns
    -------
    A display-ready string.  Returns an empty string only when the product is
    entirely absent from the database (not a fabrication).
    """
    product_id = product_id.strip()

    # 1. Check the product_names catalogue first
    try:
        entry = await db["product_names"].find_one({"product_id": product_id})
        if entry and entry.get("custom_name", "").strip():
            return entry["custom_name"].strip()
    except Exception:
        logger.debug("product_names lookup failed for %s", product_id, exc_info=True)

    # 2. Fall back to the products collection
    try:
        product = await db["products"].find_one({"product_id": product_id})
    except Exception:
        logger.warning("products lookup failed for %s", product_id, exc_info=True)
        product = None

    if not product:
        logger.debug("Product not found in database: %s", product_id)
        return ""

    # Prefer a non-generic existing name/label if present
    for field in ("name", "label"):
        value = str(product.get(field, "")).strip()
        # Skip values that are purely the auto-generated default "Product N" with no extra info
        if value and not re.fullmatch(r"[Pp]roduct\s+\d+", value):
            return value

    # 3. Synthesise a fallback — purely from the product record, nothing invented
    return _fallback_name(product)


async def get_all_product_names(db) -> Dict[str, str]:
    """
    Return a mapping of product_id → display_name for every product in the
    database, applying the same three-priority resolution as
    :func:`get_product_display_name`.

    Returns
    -------
    Dict[str, str] — may be empty if the products collection is empty.
    """
    result: Dict[str, str] = {}

    # Load all custom names in one query for efficiency
    try:
        custom_entries = await db["product_names"].find({}).to_list(length=100_000)
        custom_map: Dict[str, str] = {
            e["product_id"]: e["custom_name"].strip()
            for e in custom_entries
            if e.get("product_id") and e.get("custom_name", "").strip()
        }
    except Exception:
        logger.warning("Could not load product_names collection", exc_info=True)
        custom_map = {}

    # Load all products
    try:
        products = await db["products"].find({}).to_list(length=100_000)
    except Exception:
        logger.error("Could not load products collection", exc_info=True)
        return result

    for product in products:
        pid = str(product.get("product_id", "")).strip()
        if not pid:
            continue

        if pid in custom_map:
            result[pid] = custom_map[pid]
            continue

        # Try dataset name/label fields
        for field in ("name", "label"):
            value = str(product.get(field, "")).strip()
            if value and not re.fullmatch(r"[Pp]roduct\s+\d+", value):
                result[pid] = value
                break
        else:
            result[pid] = _fallback_name(product)

    logger.debug("get_all_product_names: resolved %d products", len(result))
    return result


async def set_product_name(
    db,
    product_id: str,
    name: str,
    category_label: str = "",
    description: str = "",
) -> Dict[str, Any]:
    """
    Assign a custom display name to a product.

    Writes (or updates) a document in the ``product_names`` collection and also
    updates the ``label`` field on the product itself so that plain product
    queries reflect the new name without requiring a join.

    Parameters
    ----------
    db:             The database instance.
    product_id:     Canonical product ID, e.g. "prod_42".
    name:           Custom display name supplied by the admin.
    category_label: Optional free-text category label override.
    description:    Optional free-text description / note.

    Returns
    -------
    The persisted ``product_names`` document.

    Raises
    ------
    ValueError: if ``product_id`` format is invalid or ``name`` is blank.
    LookupError: if the product does not exist in the products collection.
    """
    product_id = product_id.strip()
    name = name.strip()

    if not _validate_product_id(product_id):
        raise ValueError(
            f"Invalid product_id format: '{product_id}'. "
            "Expected 'prod_<int>' or 'P<int>'."
        )
    if not name:
        raise ValueError("name must not be blank.")

    # Verify the product exists
    product = await db["products"].find_one({"product_id": product_id})
    if not product:
        raise LookupError(f"Product '{product_id}' not found in products collection.")

    now = _now_iso()
    doc = {
        "product_id":    product_id,
        "custom_name":   name,
        "category_label": category_label.strip(),
        "description":   description.strip(),
        "updated_at":    now,
    }

    # Upsert into the product_names catalogue
    try:
        existing = await db["product_names"].find_one({"product_id": product_id})
        if existing:
            await db["product_names"].update_one(
                {"product_id": product_id},
                {"$set": doc},
            )
            logger.info("Updated product name: %s → '%s'", product_id, name)
        else:
            await db["product_names"].insert_one(doc)
            logger.info("Inserted product name: %s → '%s'", product_id, name)
    except Exception as exc:
        logger.error("Failed to persist product name for %s: %s", product_id, exc)
        raise

    # Sync the label field back onto the products document
    try:
        await db["products"].update_one(
            {"product_id": product_id},
            {"$set": {"label": name, "updated_at": now}},
        )
    except Exception:
        logger.warning(
            "Could not sync label field for %s (product_names entry was saved).",
            product_id,
            exc_info=True,
        )

    return doc


async def get_category_label(cat_id: int, inferred: bool = True) -> str:
    """
    Return the display label for a first_category_id.

    Parameters
    ----------
    cat_id:   Integer category ID (0-31).
    inferred: If True, append the INFERRED warning suffix to the label.

    Returns
    -------
    A string such as "Fresh Produce [INFERRED]" or "Fresh Produce".
    Returns "Category <N>" if the ID is not in the known table.
    """
    label = INFERRED_CAT1_LABELS.get(int(cat_id), f"Category {cat_id}")
    if inferred:
        return f"{label} [INFERRED]"
    return label


async def search_products_by_name(
    db,
    query: str,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """
    Search products by display name or product ID (case-insensitive).

    Searches across:
      - Custom names in the ``product_names`` catalogue.
      - The ``name`` / ``label`` fields on products.
      - The ``product_id`` string itself.

    Parameters
    ----------
    db:    The database instance.
    query: Search string.  An empty string returns the first ``limit`` products.
    limit: Maximum number of results to return (capped at 200).

    Returns
    -------
    List of dicts: ``{product_id, display_name, category_label, source}``

    ``source`` is one of:
      - ``"custom_name"``    – name was set by an admin via set_product_name.
      - ``"dataset_label"``  – name comes from the product's own name/label field.
      - ``"id_only"``        – only an auto-generated fallback is available.
    """
    limit = min(max(1, limit), 200)
    query = (query or "").strip()

    # Load custom name catalogue and products
    try:
        custom_entries = await db["product_names"].find({}).to_list(length=100_000)
        custom_map: Dict[str, Dict[str, str]] = {
            e["product_id"]: e
            for e in custom_entries
            if e.get("product_id")
        }
    except Exception:
        logger.warning("product_names lookup failed in search", exc_info=True)
        custom_map = {}

    # Build the mongo-compatible query for the products collection
    if query:
        db_query: Dict[str, Any] = {
            "$or": [
                {"product_id": {"$regex": re.escape(query), "$options": "i"}},
                {"name":       {"$regex": re.escape(query), "$options": "i"}},
                {"label":      {"$regex": re.escape(query), "$options": "i"}},
            ]
        }
    else:
        db_query = {}

    try:
        products = (
            await db["products"]
            .find(db_query)
            .limit(limit * 5)  # over-fetch so we can filter custom-name matches too
            .to_list(length=limit * 5)
        )
    except Exception:
        logger.error("products search failed for query '%s'", query, exc_info=True)
        return []

    # Also include products whose custom name matches but whose product record wouldn't
    # have been returned by the db query above (e.g. the dataset label is still "Product 42")
    matched_ids = {p["product_id"] for p in products}
    if query:
        pattern = re.compile(re.escape(query), re.IGNORECASE)
        for pid, entry in custom_map.items():
            if pid not in matched_ids and pattern.search(entry.get("custom_name", "")):
                try:
                    extra = await db["products"].find_one({"product_id": pid})
                    if extra:
                        products.append(extra)
                        matched_ids.add(pid)
                except Exception:
                    pass

    results: List[Dict[str, Any]] = []
    for product in products:
        pid = str(product.get("product_id", "")).strip()
        if not pid:
            continue

        cat_id = product.get("category_id")
        cat_label = (
            await get_category_label(cat_id, inferred=True)
            if cat_id is not None
            else ""
        )

        if pid in custom_map and custom_map[pid].get("custom_name", "").strip():
            display_name = custom_map[pid]["custom_name"].strip()
            # Override category_label with the stored one if present
            if custom_map[pid].get("category_label", "").strip():
                cat_label = custom_map[pid]["category_label"].strip()
            source = "custom_name"
        else:
            dataset_name = ""
            for field in ("name", "label"):
                value = str(product.get(field, "")).strip()
                if value and not re.fullmatch(r"[Pp]roduct\s+\d+", value):
                    dataset_name = value
                    break

            if dataset_name:
                display_name = dataset_name
                source = "dataset_label"
            else:
                display_name = _fallback_name(product)
                source = "id_only"

        results.append({
            "product_id":    pid,
            "display_name":  display_name,
            "category_label": cat_label,
            "source":        source,
        })

    # Deduplicate (possible if a product appeared in both db query and custom-name scan)
    seen: set = set()
    unique_results: List[Dict[str, Any]] = []
    for r in results:
        if r["product_id"] not in seen:
            seen.add(r["product_id"])
            unique_results.append(r)

    return unique_results[:limit]


async def bulk_import_names(
    db,
    mappings: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Import a batch of custom product name mappings.

    Each mapping must contain at least ``product_id`` and ``name``.
    Optional fields: ``category_label``, ``description``.

    Parameters
    ----------
    db:       The database instance.
    mappings: List of dicts, each with keys ``product_id``, ``name``,
              and optionally ``category_label``, ``description``.

    Returns
    -------
    ``{"imported": int, "skipped": int, "errors": list[str]}``
    """
    imported = 0
    skipped  = 0
    errors: List[str] = []

    for idx, mapping in enumerate(mappings):
        # Tolerate both 'name' and 'custom_name' as the name key
        pid  = str(mapping.get("product_id", "")).strip()
        name = str(mapping.get("name") or mapping.get("custom_name") or "").strip()
        cat_label   = str(mapping.get("category_label", "")).strip()
        description = str(mapping.get("description", "")).strip()

        if not pid:
            errors.append(f"Row {idx}: missing product_id — skipped.")
            skipped += 1
            continue

        if not name:
            errors.append(f"Row {idx} ({pid}): missing name — skipped.")
            skipped += 1
            continue

        if not _validate_product_id(pid):
            errors.append(
                f"Row {idx}: invalid product_id format '{pid}' "
                "(expected 'prod_<int>' or 'P<int>') — skipped."
            )
            skipped += 1
            continue

        try:
            await set_product_name(db, pid, name, cat_label, description)
            imported += 1
        except LookupError as exc:
            errors.append(f"Row {idx} ({pid}): {exc} — skipped.")
            skipped += 1
        except Exception as exc:
            logger.error("bulk_import_names error at row %d (%s): %s", idx, pid, exc)
            errors.append(f"Row {idx} ({pid}): unexpected error — {exc}.")
            skipped += 1

    logger.info(
        "bulk_import_names: imported=%d, skipped=%d, errors=%d",
        imported, skipped, len(errors),
    )
    return {"imported": imported, "skipped": skipped, "errors": errors}


async def export_product_catalogue(db) -> List[Dict[str, Any]]:
    """
    Export every product with its resolved display name and all available metadata.

    Suitable for CSV download: each dict in the returned list maps directly to a
    CSV row.  Fields included:

    ``product_id``, ``display_name``, ``name_source``, ``custom_name``,
    ``category_id``, ``category_label``, ``subcategory_id``,
    ``subcategory3_id``, ``management_group_id``, ``management_group_label``,
    ``city_id``, ``city_label``, ``status``, ``current_stock``, ``unit``,
    ``description``

    Returns
    -------
    List of dicts — one per product, sorted by numeric product ID ascending.
    """
    # Load all custom names
    try:
        custom_entries = await db["product_names"].find({}).to_list(length=100_000)
        custom_map: Dict[str, Dict[str, Any]] = {
            e["product_id"]: e
            for e in custom_entries
            if e.get("product_id")
        }
    except Exception:
        logger.warning("product_names lookup failed in export", exc_info=True)
        custom_map = {}

    # Load all products
    try:
        products = await db["products"].find({}).to_list(length=100_000)
    except Exception:
        logger.error("products load failed in export", exc_info=True)
        return []

    rows: List[Dict[str, Any]] = []
    for product in products:
        pid = str(product.get("product_id", "")).strip()
        if not pid:
            continue

        cat_id  = product.get("category_id")
        mgmt_id = product.get("management_group_id")
        city_id = product.get("city_id")

        cat_label_raw  = INFERRED_CAT1_LABELS.get(int(cat_id), f"Category {cat_id}") if cat_id is not None else ""
        mgmt_label     = MGMT_GROUP_LABELS.get(int(mgmt_id), f"Group {mgmt_id}") if mgmt_id is not None else ""
        city_label     = CITY_LABELS.get(int(city_id), f"City {city_id}") if city_id is not None else ""

        entry = custom_map.get(pid, {})
        custom_name = entry.get("custom_name", "").strip()

        # Resolve display name and source
        if custom_name:
            display_name = custom_name
            name_source  = "custom_name"
            # Allow the custom catalogue to override category label
            exported_cat_label = entry.get("category_label", "").strip() or f"{cat_label_raw} [INFERRED]"
        else:
            dataset_name = ""
            for field in ("name", "label"):
                value = str(product.get(field, "")).strip()
                if value and not re.fullmatch(r"[Pp]roduct\s+\d+", value):
                    dataset_name = value
                    break

            if dataset_name:
                display_name = dataset_name
                name_source  = "dataset_label"
            else:
                display_name = _fallback_name(product)
                name_source  = "id_only"

            exported_cat_label = f"{cat_label_raw} [INFERRED]" if cat_label_raw else ""

        rows.append({
            "product_id":           pid,
            "display_name":         display_name,
            "name_source":          name_source,
            "custom_name":          custom_name,
            "category_id":          cat_id if cat_id is not None else "",
            "category_label":       exported_cat_label,
            "subcategory_id":       product.get("subcategory_id", ""),
            "subcategory3_id":      product.get("subcategory3_id", ""),
            "management_group_id":  mgmt_id if mgmt_id is not None else "",
            "management_group_label": mgmt_label,
            "city_id":              city_id if city_id is not None else "",
            "city_label":           city_label,
            "status":               product.get("status", ""),
            "current_stock":        product.get("current_stock", ""),
            "unit":                 product.get("unit", ""),
            "description":          entry.get("description", product.get("description", "")),
        })

    # Sort by integer product ID for a deterministic CSV column order
    def _sort_key(row: Dict[str, Any]) -> int:
        m = re.search(r"\d+", str(row.get("product_id", "")))
        return int(m.group()) if m else 0

    rows.sort(key=_sort_key)
    logger.info("export_product_catalogue: %d rows", len(rows))
    return rows


async def get_enriched_product(db, product_id: str) -> Dict[str, Any]:
    """
    Return a product document enriched with all available display metadata.

    Fields added beyond the raw product record
    ------------------------------------------
    ``display_name``         – best available name (custom → label → fallback)
    ``name_source``          – "custom_name" | "dataset_label" | "id_only"
    ``custom_name``          – admin-assigned name (empty string if not set)
    ``category_label``       – INFERRED category name string with warning suffix
    ``category_label_raw``   – INFERRED category name without warning suffix
    ``category_label_warning`` – the CAT1_LABEL_WARNING constant
    ``management_group_label`` – e.g. "Store Group B"
    ``city_label``           – e.g. "City 5"

    Parameters
    ----------
    db:         The database instance.
    product_id: Canonical product ID string, e.g. "prod_42".

    Returns
    -------
    Enriched product dict, or empty dict if the product does not exist.
    """
    product_id = product_id.strip()

    # Fetch base product record
    try:
        product = await db["products"].find_one({"product_id": product_id})
    except Exception:
        logger.error("products lookup failed for %s", product_id, exc_info=True)
        return {}

    if not product:
        logger.debug("get_enriched_product: product not found — %s", product_id)
        return {}

    # Stringify _id so the dict is JSON-serialisable
    product = dict(product)
    product["_id"] = str(product.get("_id", ""))

    # Fetch custom name entry
    try:
        entry = await db["product_names"].find_one({"product_id": product_id})
    except Exception:
        logger.warning("product_names lookup failed for %s", product_id, exc_info=True)
        entry = None

    entry = entry or {}
    custom_name = entry.get("custom_name", "").strip()

    # Resolve display name + source
    if custom_name:
        display_name = custom_name
        name_source  = "custom_name"
    else:
        dataset_name = ""
        for field in ("name", "label"):
            value = str(product.get(field, "")).strip()
            if value and not re.fullmatch(r"[Pp]roduct\s+\d+", value):
                dataset_name = value
                break

        if dataset_name:
            display_name = dataset_name
            name_source  = "dataset_label"
        else:
            display_name = _fallback_name(product)
            name_source  = "id_only"

    # Resolve category, management group, city labels
    cat_id  = product.get("category_id")
    mgmt_id = product.get("management_group_id")
    city_id = product.get("city_id")

    cat_label_raw = (
        INFERRED_CAT1_LABELS.get(int(cat_id), f"Category {cat_id}")
        if cat_id is not None else ""
    )
    # Let the custom catalogue override the category label
    if custom_name and entry.get("category_label", "").strip():
        cat_label_display = entry["category_label"].strip()
    else:
        cat_label_display = f"{cat_label_raw} [INFERRED]" if cat_label_raw else ""

    mgmt_label = (
        MGMT_GROUP_LABELS.get(int(mgmt_id), f"Group {mgmt_id}")
        if mgmt_id is not None else ""
    )
    city_label = (
        CITY_LABELS.get(int(city_id), f"City {city_id}")
        if city_id is not None else ""
    )

    # Merge enrichment fields into the product dict
    product.update({
        "display_name":           display_name,
        "name_source":            name_source,
        "custom_name":            custom_name,
        "category_label":         cat_label_display,
        "category_label_raw":     cat_label_raw,
        "category_label_warning": CAT1_LABEL_WARNING,
        "management_group_label": mgmt_label,
        "city_label":             city_label,
        # Include any extra fields stored in the custom-name entry
        "catalogue_description":  entry.get("description", ""),
        "catalogue_updated_at":   entry.get("updated_at", ""),
    })

    return product
