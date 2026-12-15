"""The loader's text processing, on a tiny menu written in Python."""

from pathlib import Path

from excel_reader import Sheet, clean_value, read_folder
from load_excel import load
from text_processor import build_menu_items, build_records, content_hash, humanize, make_record_id

SHEETS = [
    Sheet("Menu_Items", [
        {"Menu_ID": "M1", "Item_Name": "Test Karahi", "Category_ID": "C1", "Description": "Spicy",
         "Price_PKR": 1750, "Status": "Active"},
        {"Menu_ID": "M2", "Item_Name": "Secret Dish", "Category_ID": "C1", "Price_PKR": 900, "Status": "Draft"},
    ]),
    Sheet("Categories", [{"Category_ID": "C1", "Category_Name": "Pakistani", "Description": None}]),
    Sheet("Variants", [{"Menu_ID": "M1", "Variant_Name": "Half", "Price_PKR": 1750},
                       {"Menu_ID": "M1", "Variant_Name": "Full", "Price_PKR": 3150}]),
    Sheet("Item_Aliases", [{"Menu_ID": "M1", "Customer_Phrase": "kadai"}]),
]


def test_clean_value():
    assert clean_value(420.0) == 420
    assert clean_value(float("nan")) is None
    assert clean_value("  Raita ") == "Raita"
    assert clean_value("   ") is None


def test_humanize():
    assert humanize("Opening_Hours") == "Opening Hours"


def test_one_text_per_dish_joins_the_menu_sheets():
    dish = next(r for r in build_records(SHEETS) if r["kind"] == "menu_item")
    for expected in ("Test Karahi", "Pakistani", "Spicy", "Half Rs 1,750", "Full Rs 3,150", "kadai"):
        assert expected in dish["content"]
    assert "M1" not in dish["content"]  # ids mean nothing to a customer


def test_dishes_that_are_not_active_are_skipped():
    assert [item["name"] for item in build_menu_items(SHEETS)] == ["Test Karahi"]


def test_row_text_leaves_out_empty_cells_and_ids():
    category = next(r for r in build_records(SHEETS) if r["kind"] == "info")
    assert category["content"] == "Categories | Category Name: Pakistani"


def test_ids_and_hashes_are_repeatable():
    assert make_record_id("menu", "M1") == make_record_id("menu", "M1") != make_record_id("menu", "M2")
    assert content_hash("a", "model") == content_hash("a", "model") != content_hash("b", "model")
    assert content_hash("a", "model") != content_hash("a", "other model")


def test_loading_twice_embeds_only_once():
    class FakeStore:
        docs = {}

        def stored_hashes(self):
            return {key: doc["content_hash"] for key, doc in self.docs.items()}

        def upsert(self, records):
            for r in records:
                self.docs[r["_id"]] = self.docs.get(r["_id"], {}) | r

        def hide_missing(self, current_ids):
            return 0

    class FakeEmbedder:
        def embed(self, texts):
            return [[1.0, 0.0] for _ in texts]

    store = FakeStore()
    assert load(build_records(SHEETS), store, "model", FakeEmbedder)["embedded"] == 2
    assert load(build_records(SHEETS), store, "model", FakeEmbedder)["embedded"] == 0
    assert all(doc["embedding"] for doc in store.docs.values())


def test_the_demo_workbook_can_be_read():
    records = build_records(read_folder(Path(__file__).parent.parent / "data"))
    assert len({r["_id"] for r in records}) == len(records)
    assert "Chicken Biryani" in [r["title"] for r in records]
    assert "Beef Nihari" not in [r["title"] for r in records]  # its status is Draft
