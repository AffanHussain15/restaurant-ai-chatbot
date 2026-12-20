from search import SemanticSearch


class FakeStore:
    def load_active(self, model):
        return [
            {"kind": "menu_item", "title": "Tea", "content": "Tea", "embedding": [1.0, 0.0],
             "data": {"name": "Tea", "category": "Drinks", "price": 160, "sizes": []}},
            {"kind": "menu_item", "title": "Pizza", "content": "Pizza", "embedding": [0.0, 2.0],
             "data": {"name": "Pizza", "category": "Pizza", "price": 1090, "sizes": [{"name": "Small"}]},
             "sold_out": True},
        ]


class FakeEmbedder:
    model = "fake"

    def embed_query(self, text):
        return [0.9, 0.1]  # points almost the same way as "Tea"


def test_closest_meaning_comes_first():
    results = SemanticSearch(FakeStore(), FakeEmbedder()).search("chai", top_k=2)
    assert [r["title"] for r in results] == ["Tea", "Pizza"]


def test_unrelated_records_are_left_out():
    results = SemanticSearch(FakeStore(), FakeEmbedder()).search("chai", top_k=2, min_score=0.5)
    assert [r["title"] for r in results] == ["Tea"]


def test_menu_overview_lists_every_dish():
    overview = SemanticSearch(FakeStore(), FakeEmbedder()).menu_overview()
    assert overview == "Drinks: Tea (Rs 160)\nPizza: Pizza (from Rs 1,090) [SOLD OUT today]"


def test_sold_out_dishes_are_marked_for_the_llm():
    results = SemanticSearch(FakeStore(), FakeEmbedder()).search("chai", top_k=2)
    assert results[0]["content"] == "Tea"
    assert results[1]["content"] == "Pizza\nAvailability: SOLD OUT today"
