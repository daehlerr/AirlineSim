"""to-do 239: one file per page with the page's facts (data_<page>(q) -> (facts, buttons)), for the interface (api.py).
A facts function only reads the game. Each page's HTML is in views/<page>.py, drawn from these facts (to-do 239 part 2)."""
import importlib

# the menu's pages and the details windows: page name -> module in this folder
PAGE_FILES = {"game": "game", "combined": "combined", "airports": "airports", "fleet": "fleet", "routes": "routes", "policy": "policy",
              "airlines": "airlines", "auctions": "auctions", "reports": "reports", "map": "map", "tracking": "tracking",
              "settings": "settings", "messages": "messages", "log": "log", "compare": "compare", "sitemap": "sitemap", "way": "way", "dashboard": "dashboard", "mail": "mail", "deals": "deals",
              "aircraft_details": "windows", "route_details": "windows", "trace": "windows", "person": "windows",
              "travellers": "windows", "track_aircraft": "windows"}
WINDOWS = [("aircraft_details", "Aircraft window"), ("route_details", "Route details"), ("trace", "Flight trace"),
           ("person", "One traveller"), ("travellers", "Travellers"), ("track_aircraft", "Track aircraft")]


class _Lazy(dict):
    """PAGE_DATA[name] -> the page's facts function, imported when first asked (the files import web.py)"""
    def get(self, name, default=None):
        mod = PAGE_FILES.get(name)
        if mod is None:
            return default
        m = importlib.import_module("airlinesim.pages." + mod)
        return getattr(m, "data_" + name, default)

    def __contains__(self, name):
        return name in PAGE_FILES

    def __iter__(self):
        return iter(PAGE_FILES)

    def keys(self):
        return PAGE_FILES.keys()


PAGE_DATA = _Lazy()
