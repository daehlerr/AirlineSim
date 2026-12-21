"""seams.py -- the two seams of the federation (stage F0 of the federation design, to-do 76).

The game reaches airports and the bank only through the two small interfaces here. Behind each sits a stand-in. The
*classic* stand-ins are the game's rules as they were before the seams (two slots, the rights price by market, the delay,
one departure cost per type; a bank that buys aircraft back, bids half the price paid in every auction, lends nothing and
gives three months of grace), so a game with both classic stand-ins plays to the cent as it did: the cash baselines and
the C++ engine's kept games are the proof.

A later stage puts a living airport authority or a lending bank behind the same questions; nothing that asks them changes.

The questions other modules ask stay where they always were (data.landing_rights_price, data.rights_delay_months,
data.departure_cost, data.aircraft_sale_value, regional.slots, auctions.grace_months): each of those now passes the
question to the stand-in chosen here, and the classic stand-in answers with the rule's old body (the _classic_ function
beside it). So every caller, old and new, goes through the seam without knowing it.

Config "Federation": {"Airports": "classic", "Bank": "classic"} names the stand-ins; a missing key means classic.
"""
from .state import S


class ClassicAirports:
    """today's airports: the rules of rights.py, data.py and regional.py"""
    name = "classic"
    words = "classic airports: two slots each, landing rights bought once in the monthly draft, one departure cost per type"

    def slots(self, code):
        """landing slots at the airport"""
        from . import regional as RG
        return RG._classic_slots(code)

    def access_price(self, code, yr=None):
        """dollars for access (landing rights) at the airport in year yr"""
        from . import data as D
        return D._classic_landing_rights_price(code, yr)

    def access_delay_months(self, date):
        """months from buying access on `date` until it can be used"""
        from . import data as D
        return D._classic_rights_delay_months(date)

    def departure_fee(self, typ, yr, code=None):
        """what one departure of an aircraft of type typ costs in year yr (classic: the same at every airport)"""
        from . import data as D
        return D._classic_departure_cost(typ, yr)


class ClassicBank:
    """today's bank: it buys aircraft back, bids in every auction, lends nothing and charges no interest"""
    name = "classic"
    words = ("classic bank: buys aircraft back at their sale value, bids a fixed share of the price paid in every auction, "
             "no loans and no interest, bankruptcy after the months of grace with cash below zero")

    def buy_back_price(self, aid):
        """what the bank pays for aircraft aid today"""
        from . import data as D
        return D._classic_aircraft_sale_value(aid)

    def rights_share(self):
        """the share of the price paid that the bank reckons landing rights are worth (its bid in an auction; net worth)"""
        from .util import cfg
        return cfg("Auction", "BankBidFraction")

    def auction_bid(self, original_price):
        """the bank's bid in an auction of a slot first bought for original_price"""
        return float(round(self.rights_share() * original_price))

    def grace_months(self):
        """months an airline may stay below zero before it is bankrupt"""
        return S.config.get("Bankruptcy", {}).get("GraceMonths", 3)

    def interest_rate(self, p, cash):
        """yearly interest on airline p's cash balance (classic: none, above or below zero)"""
        return 0.0

    def credit_limit(self, p):
        """how far below zero airline p may go on credit (classic: nothing)"""
        return 0.0


AIRPORT_STAND_INS = {"classic": ClassicAirports}
BANK_STAND_INS = {"classic": ClassicBank}
_NOW = {"airports": ClassicAirports(), "bank": ClassicBank()}


def airports():
    """the stand-in (or federate) that answers for airports"""
    return _NOW["airports"]


def bank():
    """the stand-in (or federate) that answers for the bank"""
    return _NOW["bank"]


def names(config=None):
    """(airports, bank): the names the configuration asks for; a missing key is classic"""
    c = (S.config if config is None else config) or {}
    f = c.get("Federation") if isinstance(c, dict) else None
    f = f if isinstance(f, dict) else {}
    return str(f.get("Airports", "classic")), str(f.get("Bank", "classic"))


def select(config=None):
    """sets the stand-ins from the game's configuration (a new game, a load, a changed setting). A name this build does not
    have plays as classic, and the text returned says so (None when all is as asked)"""
    a, b = names(config)
    problems = []
    if a not in AIRPORT_STAND_INS:
        problems.append('airports "%s" are not in this build: classic airports are used' % a)
        a = "classic"
    if b not in BANK_STAND_INS:
        problems.append('the bank "%s" is not in this build: the classic bank is used' % b)
        b = "classic"
    if _NOW["airports"].name != a:
        _NOW["airports"] = AIRPORT_STAND_INS[a]()
    if _NOW["bank"].name != b:
        _NOW["bank"] = BANK_STAND_INS[b]()
    return "; ".join(problems) or None


def classic_q():
    """both seams are answered by the classic stand-ins (the C++ engine plays only such a game)"""
    return _NOW["airports"].name == "classic" and _NOW["bank"].name == "classic"
