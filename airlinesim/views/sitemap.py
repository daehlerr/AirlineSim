"""to-do 239 part 2: the Site map, drawn from its facts (pages/sitemap.py)"""
from ..pages.sitemap import data_sitemap
from ..web import (esc, layout)


def page_sitemap(q):
    """build 67 (to-do 215, Richard): every page with its sections and buttons on one page"""
    from .. import findx as FX
    facts, _ = data_sitemap(q)
    return layout("sitemap", "Site map", "<h2>Site map</h2>" + FX.sitemap_html(facts["items"], esc))
