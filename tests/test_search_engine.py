import sys
import types
import unittest

# Allow lightweight local tests when ddgs is not installed; production installs it from requirements.txt.
try:
    import ddgs  # noqa: F401
except ModuleNotFoundError:
    stub = types.ModuleType("ddgs")
    stub.DDGS = object
    sys.modules["ddgs"] = stub

from search_engine import expand_query, relevance, clean_url

class SearchTests(unittest.TestCase):
    def test_persian_alias(self):
        self.assertIn("Minecraft game", expand_query("ماینکرافت چیست")[1])
    def test_ranking(self):
        good = relevance("Minecraft game","Minecraft game guide","Minecraft is a sandbox game")
        bad = relevance("Minecraft game","Instagram photos","Explore places nearby")
        self.assertGreater(good,bad)
    def test_tracking_cleanup(self):
        self.assertEqual(clean_url("https://www.example.com/watch?v=12&utm_source=x#top"),
                         "https://example.com/watch?v=12")

if __name__ == "__main__":
    unittest.main()
