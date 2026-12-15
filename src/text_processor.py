"""Step 2 of the loader: turn rows into readable text, because an embedding model reads text, not tables.

A menu item is spread over several sheets (Menu_Items, Categories, Variants, Item_Aliases). They are joined
into ONE text per dish, so a question about the dish finds everything about it in one place. The rows of the
other sheets (branches, opening hours, ...) become one text each.
"""

import hashlib
import re

from excel_reader import Sheet

MENU_SHEETS = {"Menu_Items", "Variants", "Item_Aliases"}  # joined into the dish texts


def humanize(name: str) -> str:
    """'Price_PKR' -> 'Price PKR'"""
    return re.sub(r"[_\s]+", " ", name).strip()


def content_hash(text: str, model: str) -> str:
    """Changes when the text or the model changes. Same hash = the stored embedding is still right."""
    return hashlib.sha256(f"{model}\n{text}".encode("utf-8")).hexdigest()


def make_record_id(*parts) -> str:
    """The same row gets the same id on every run, so loading twice never creates duplicates."""
    return hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:32]


def build_row_text(sheet_name: str, row: dict) -> str:
    """'Branches | Branch Name: ... | Address: ...'. Empty cells and id columns are left out."""
    parts = [humanize(sheet_name)]
    for column, value in row.items():
        if value is not None and not column.lower().endswith("_id"):
            parts.append(f"{humanize(column)}: {value}")
    return " | ".join(parts)


def build_menu_text(item: dict) -> str:
    """A short description of one dish, in plain words."""
    lines = [f"Menu item: {item['name']}"]
    if item.get("category"):
        lines.append(f"Category: {item['category']}")
    if item.get("description"):
        lines.append(f"Description: {item['description']}")
    if item.get("price") is not None:
        lines.append(f"Price: Rs {item['price']:,}")
    if item.get("sizes"):
        lines.append("Sizes: " + ", ".join(f"{s['name']} Rs {s['price']:,}" for s in item["sizes"]))
    if item.get("dietary"):
        lines.append(f"Dietary: {item['dietary']}")
    if item.get("serving_time"):
        lines.append(f"Served: {item['serving_time']}")
    if item.get("aliases"):
        lines.append("Customers may call it: " + ", ".join(item["aliases"]))
    return "\n".join(lines)


def _rows(sheets: list[Sheet], name: str) -> list[dict]:
    return [row for sheet in sheets if sheet.name == name for row in sheet.rows]


def build_menu_items(sheets: list[Sheet]) -> list[dict]:
    """Join the menu sheets on Menu_ID / Category_ID. Dishes that aren't Active are skipped."""
    categories = {row["Category_ID"]: row["Category_Name"] for row in _rows(sheets, "Categories")}
    items = []
    for row in _rows(sheets, "Menu_Items"):
        if row.get("Status") != "Active":
            continue
        menu_id = row["Menu_ID"]
        items.append({
            "menu_id": menu_id,
            "name": row["Item_Name"],
            "category": categories.get(row.get("Category_ID")),
            "description": row.get("Description"),
            "price": row.get("Price_PKR"),
            "dietary": row.get("Dietary"),
            "serving_time": row.get("Serving_Time"),
            "sizes": [{"name": v["Variant_Name"], "price": v["Price_PKR"]}
                      for v in _rows(sheets, "Variants") if v["Menu_ID"] == menu_id],
            "aliases": [a["Customer_Phrase"] for a in _rows(sheets, "Item_Aliases") if a["Menu_ID"] == menu_id],
        })
    return items


def build_records(sheets: list[Sheet]) -> list[dict]:
    """Everything the loader stores: one record per dish, one per row of the other sheets."""
    records = []
    for item in build_menu_items(sheets):
        records.append({"_id": make_record_id("menu", item["menu_id"]), "kind": "menu_item",
                        "title": item["name"], "content": build_menu_text(item), "data": item})
    for sheet in sheets:
        if sheet.name in MENU_SHEETS:
            continue
        for row in sheet.rows:
            key, title = list(row.values())[:2]  # the first column is the row's key, the second its name
            records.append({"_id": make_record_id(sheet.name, key), "kind": "info", "title": str(title or key),
                            "content": build_row_text(sheet.name, row), "data": row})
    return records
