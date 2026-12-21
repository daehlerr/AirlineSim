"""to-do 520 (Richard 7 Dec 2026): the Combined page's facts: the Airports, Routes and Fleet pages' facts together, for a
Classic game played from one page"""
BUTTONS = ("buy_rights", "cancel", "create_route", "buy_aircraft", "default_split", "cancel_order", "assign_route",
           "unassign", "order_route", "assign_all_idle")


def data_combined(q):
    from .airports import data_airports
    from .routes import data_routes
    from .fleet import data_fleet
    return {"airports": data_airports(q)[0], "routes": data_routes(q)[0], "fleet": data_fleet(q)[0]}, BUTTONS
