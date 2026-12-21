"""to-do 239: the Site map's facts: every page with its sections and buttons (the Find list, findx.py)"""
from ..api import W

BUTTONS = ()


def data_sitemap(q):
    from .. import findx as FX
    return {"items": W().find_index(), "synonyms": FX.SYNONYMS}, BUTTONS
