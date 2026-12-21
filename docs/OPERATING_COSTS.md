# Aircraft operating costs (answer to spec question 3-a-2)

*Copy from the Wolfram Language version (8 Oct 2026), with file names changed to those of the Python port.*

## Where to find real figures

| Source | What it gives | Years |
|---|---|---|
| US Civil Aeronautics Board, *Aircraft Operating Cost and Performance Report* (annual). Library record: [UNT Libraries](https://mocat.library.unt.edu/catalog/949-791) | Direct operating cost by aircraft type: per block hour, per aircraft mile, per seat mile. This is the standard historical source. | 1965–1984 |
| R. J. Gordon, "Commercial Aircraft", ch. 4 of *The Measurement of Durable Goods Prices* (NBER, 1990). [PDF](https://www.nber.org/system/files/chapters/c8312/c8312.pdf) | Table 4.8: operating cost per available seat mile for about 20 types (DC-6B, DC-7, Electra, 707, 720B, 727, 747, DC-9 ...), taken from the CAB report. | 1965–1982 |
| G. N. Sarames, "Aircraft Technology, Impact on Costs and Yields", TRB Circular 230 (1980). [PDF](https://onlinepubs.trb.org/Onlinepubs/trcircular/230/230-012.pdf) | Direct operating cost per seat mile by generation, in 1976 dollars: DC-3 5.9¢, Constellation 3.9¢, 707/DC-8 2.9¢, 747 1.0¢. Also the fall in airline yields from 1950 to 1980. | 1936–1980 |
| Air Transport Association, *Standard Method of Estimating Comparative Direct Operating Costs of Turbine Powered Transport Airplanes* (1967). [Summary, Stanford](http://aerodesign.stanford.edu/aircraftdesign/cost/atamethod.html) | Formulas for crew, fuel, maintenance and depreciation from an aircraft's weight, thrust, speed and price. Useful for filling gaps in the tables. | method |
| D. V. Maddalon, *Estimating Airline Operating Costs*, NASA TM-78694 (1978). [PDF](https://ntrs.nasa.gov/api/citations/19780015103/downloads/19780015103.pdf) | Updates the ATA method with 1974–75 airline data for the 707, 727, 737, 747 and DC-10, including costs the ATA method leaves out (landing fees, cabin crew). | 1974–1976 |
| MIT Airline Data Project (from US DOT Form 41). [Example: cost per block hour](https://web.mit.edu/airlinedata/www/2020%2012%20Month%20Documents/Aircraft%20and%20Related/Carrier%20Detail%20Block%20Hour/American%20Airlines%20Aircraft%20Operating%20Statistics-%20Cost%20Per%20Block%20Hour%20(Unadjusted).htm) | Cost per block hour by carrier and aircraft type: fuel, crew, maintenance, ownership. Covers the 757, A320 and A330. | 1995 on |
| FAA, *Economic Values for FAA Investment and Regulatory Decisions*, section 4. [PDF](https://www.faa.gov/regulations_policies/policy_guidance/benefit_cost/econ-value-section-4-op-costs.pdf) | Present-day operating cost per block hour by aircraft class. | recent |

For 1946–1964 the CAB also published operating statistics (for example its *Handbook of Airline Statistics*). Sarames' per-seat-mile figures are the easiest bridge for the piston era.

## What the game uses now

`data/aircraft.json` has two cost columns per type, in dollars of the type's price year:

* **HourlyCost**: direct operating cost (crew, fuel, maintenance) per block hour.
* **FuelGPH** and **Fuel**: gallons burned per block hour (typical published figures, rounded estimates) and `avgas` or `jet`. The fuel part of HourlyCost (FuelGPH times the price of fuel in the price year) follows the historical price of fuel; the rest follows the consumer price index (HOW_IT_WORKS section 20).
* **DepartureCost**: landing fees and handling per departure.

Each type's costs are those of an aircraft of its 1965 fleet's age, since they were matched to 1965 figures: 1965 less the middle of its deliveries up to 1965 (DC-3 22 years, DC-6 12, B707 3; types first delivered after 1965, 3). With *Aircraft.Aging* on (new games), the crew and maintenance part of each flight's cost grows with the aircraft's age at RAND's rates: maintenance up 17.6% per year of age for the first 6 years, 3.5% per year to 12, and 0.7% per year after, with maintenance taken as 0.45 of crew and maintenance (an estimate). A new DC-6 pays 0.69 of that part and a 30-year-old one 1.06; a new B707 0.83 and a 30-year-old one 1.57.[^rand] (HOW_IT_WORKS section 20.)

[^rand]: M. Dixon, *The Maintenance Costs of Aging Aircraft: Insights from Commercial Aviation*, RAND MG-486 (2006), and its research brief RB-206.

The game adds `IndirectCostFactor` (70%) for overheads, a handling cost of $1.50 (1946 dollars) per unit carried, and a monthly fixed cost of 0.5% of the aircraft's current price. All of these rise with inflation.

## How the costs were set

The hourly and departure costs of the types flown before 1967 are set to history's figures. Each type's direct cost per seat-mile (hourly and departure costs, without the overhead) matches the cost of US airlines in 1965 at a 500-mile stage, from F. A. Spencer, "Technology, Economics, and Corporate Strategy in US Air Transportation, 1946-73", *Business and Economic History* 7 (1978), Chart 1 (the figures read from the chart are in goaltests/todo467/data/doc_by_type_1965_spencer.tsv). The DC-3 is matched at 330 miles, its longest plotted stage, and the DC-9-10 in 1966.

To match, the crew and maintenance part of each cost and the departure cost are multiplied by the same factor; the fuel part stays as it is. Types Spencer does not show take the factor of their nearest kin:

| Type | Price year | HourlyCost | DepartureCost | Direct cost in 1965, cents per seat-mile | Matched to |
|---|---|---|---|---|---|
| DC-3 | 1946 | $77 | $18 | 2.79 at 330 miles | Spencer DC-3 2.78 |
| DC-4 | 1946 | $224 | $51 | 2.40 | DC-6 factor |
| DC-6 | 1948 | $366 | $59 | 2.13 | Spencer DC-6/6B 2.13 |
| L-049 | 1946 | $271 | $47 | 2.23 | Spencer L-1049 2.23 |
| L-749 | 1947 | $321 | $54 | 2.23 | Spencer L-1049 2.23 |
| B377 | 1949 | $495 | $85 | 2.68 | mean of the DC-6 and DC-7 factors |
| Viscount | 1950 | $283 | $55 | 1.97 | Electra factor |
| DC-7 | 1953 | $551 | $99 | 2.30 | Spencer DC-7/7B/7C 2.30 |
| DC-7C | 1956 | $575 | $102 | 2.30 | Spencer DC-7/7B/7C 2.30 |
| B707 | 1958 | $839 | $157 | 1.80 | Spencer 707 1.80 |
| Electra | 1959 | $491 | $95 | 1.89 | Spencer Electra 1.89 |
| B720 | 1961 | $612 | $108 | 1.70 | Spencer 720 1.70 |
| B727-100 | 1964 | $824 | $154 | 1.70 | Spencer 727 1.70 |
| DC-9-10 | 1965 | $447 | $94 | 1.52 (1966) | Spencer DC-9 1.52 |
| B727-200 | 1967 | $921 | $177 | | B727-100 factor |
| B737-100 | 1968 | $610 | $114 | | DC-9-10 factor |
| B737-200 | 1968 | $649 | $121 | | DC-9-10 factor |
| B737 | 1969 | $642 | $121 | | DC-9-10 factor |

The factors run from 0.60 (DC-3) to 0.94 (DC-7): before, the game's direct costs were 1.3 to 2.2 times Spencer's.

**Check against 1946.** Carried back to 1946 with the consumer price index, the DC-3's direct cost is 1.69 cents per seat-mile (330 miles), the DC-4's 1.46 and the L-049's 1.35. The US domestic airlines' aircraft costs in 1946 were 1.65 cents per seat-mile, all types together (CAB totals, *Historical Statistics of the United States* (1970), Series Q 577-603; goaltests/2026-11-26_costs_vs_CAB_1946_1960_build_85). Had crew and maintenance followed airline pay instead (*Economy.LaborCosts* `history`), the same 1965 figures would give 1.17 cents in 1946, 29% below history; this is why `cpi` is the default.

The types from the B747 on (B747, B757, A320, A330 and the later 737s) keep their earlier estimates, scaled from Sarames' cost per seat mile and the capacity and speed in the spec:

| Type | Price year | HourlyCost | Check: direct cost per unit-mile |
|---|---|---|---|
| B747 | 1970 | $1,900 | 0.9¢ |
| B757 | 1983 | $2,800 | 2.0¢ |
| A320 | 1988 | $2,000 | 2.2¢ |
| A330 | 1994 | $4,500 | 1.3¢ |

They are estimates. Replace them with CAB or Form 41 figures as you find them (the CAB's *Aircraft Operating Cost and Performance Report* covers 1965-1984). Only the data file needs to change.
