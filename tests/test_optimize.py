import sys

sys.path.insert(0, ".")
from optimize import cache_key, get_cached, route, save_cached

MODELS = ["small", "bigger", "backup"]


# simple questions go to the small model
def test_routing():
    assert route("How many sick days?", MODELS)[0] == "small"
    assert route("Compare sick and vacation leave", MODELS)[0] == "bigger"
    assert sorted(route("why?", MODELS)) == sorted(MODELS)


# different documents (roles) never share an answer
def test_cache_key():
    key = cache_key("rules", "public docs", "How many sick days?")
    assert key == cache_key("rules", "public docs", "how many  sick days")
    assert key != cache_key("rules", "public + hr docs", "How many sick days?")


def test_save_and_read():
    save_cached("test-key", "8 days")
    assert get_cached("test-key") == "8 days"
    assert get_cached("missing-key") is None
