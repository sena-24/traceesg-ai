"""ESG metric catalog: synonyms, canonical units and conversion factors to the canonical unit."""
import re

# order matters: on a synonym-length tie, the earlier entry wins
CATALOG = [
    dict(key="scope2_location", label="Scope 2 (location-based)", cat="Environmental", canon="tCO2e", additive=True,
         syn=["scope 2 location", "location-based", "location based"], units={"tco2e": 1, "tco2": 1, "ktco2e": 1000, "kgco2e": 0.001}),
    dict(key="scope2_market", label="Scope 2 (market-based)", cat="Environmental", canon="tCO2e", additive=True,
         syn=["scope 2 market", "market-based", "market based"], units={"tco2e": 1, "tco2": 1, "ktco2e": 1000, "kgco2e": 0.001}),
    dict(key="scope2_emissions", label="Scope 2 emissions", cat="Environmental", canon="tCO2e", additive=True,
         syn=["scope 2", "scope2", "indirect emissions"], units={"tco2e": 1, "tco2": 1, "ktco2e": 1000, "kgco2e": 0.001}),
    dict(key="scope1_emissions", label="Scope 1 emissions", cat="Environmental", canon="tCO2e", additive=True,
         syn=["scope 1", "scope1", "direct emissions", "direct ghg"], units={"tco2e": 1, "tco2": 1, "ktco2e": 1000, "kgco2e": 0.001}),
    dict(key="scope3_emissions", label="Scope 3 emissions", cat="Environmental", canon="tCO2e", additive=True,
         syn=["scope 3", "scope3", "value chain emissions"], units={"tco2e": 1, "tco2": 1, "ktco2e": 1000, "kgco2e": 0.001}),
    dict(key="renewable_electricity", label="Renewable electricity purchased", cat="Environmental", canon="kWh", additive=True,
         syn=["renewable electricity", "electricity from renewable"], units={"kwh": 1, "mwh": 1000, "gj": 277.78}),
    dict(key="purchased_electricity", label="Purchased electricity", cat="Environmental", canon="kWh", additive=True,
         syn=["purchased electricity", "electricity purchased", "grid electricity"], units={"kwh": 1, "mwh": 1000, "gj": 277.78}),
    dict(key="energy_consumption", label="Total energy consumption", cat="Environmental", canon="GJ", additive=True,
         syn=["energy consumption", "total energy", "energy consumed", "energy use", "power consumption"],
         units={"gj": 1, "mwh": 3.6, "kwh": 0.0036, "tj": 1000, "mj": 0.001}),
    dict(key="water_consumption", label="Water consumption", cat="Environmental", canon="kL", additive=True,
         syn=["water consumption", "water withdrawal", "water consumed", "water use", "freshwater"],
         units={"kl": 1, "m3": 1, "l": 0.001}),
    dict(key="waste_generated", label="Waste generated", cat="Environmental", canon="t", additive=True,
         syn=["waste generated", "total waste", "waste generation"], excl=["hazardous", "recycl", "landfill", "e-waste", "disposed"],
         units={"t": 1, "kg": 0.001}),
    dict(key="diesel_consumption", label="Diesel consumption", cat="Environmental", canon="L", additive=True,
         syn=["diesel consumption", "diesel consumed", "diesel use"], units={"l": 1, "kl": 1000}),
    dict(key="natural_gas", label="Natural gas consumption", cat="Environmental", canon="m3", additive=True,
         syn=["natural gas consumption", "natural gas consumed", "natural gas"], units={"m3": 1}),
    dict(key="business_travel", label="Business travel distance", cat="Environmental", canon="km", additive=True,
         syn=["business travel", "air travel"], units={"km": 1}),
    dict(key="revenue", label="Revenue", cat="Governance", canon="INR crore", additive=True,
         syn=["revenue", "turnover"], units={"crore": 1}),
    dict(key="female_employees_pct", label="Women in workforce", cat="Social", canon="%", additive=False,
         syn=["women employees", "female employees", "women workforce", "female workforce", "gender diversity", "women in workforce"],
         units={"%": 1}),
    dict(key="total_employees", label="Total employees", cat="Social", canon="count", additive=True,
         syn=["total employees", "employee headcount", "total headcount", "number of employees"], units={"": 1}),
    dict(key="lost_time_injuries", label="Lost-time injuries", cat="Social", canon="count", additive=True,
         syn=["lost time injuries", "lost time injury", "lost-time injuries", "lost-time injury", "ltifr", "recordable injuries"],
         units={"": 1}),
    dict(key="board_independent_pct", label="Independent directors", cat="Governance", canon="%", additive=False,
         syn=["independent directors", "board independence", "independent board"], units={"%": 1}),
]
BY_KEY = {c["key"]: c for c in CATALOG}
UNIT_ALIASES = {"kilolitre": "kl", "kilolitres": "kl", "kiloliter": "kl", "kiloliters": "kl", "litre": "l", "litres": "l",
                "liter": "l", "liters": "l", "tonne": "t", "tonnes": "t", "ton": "t", "tons": "t", "percent": "%",
                "inrcrore": "crore", "m³": "m3"}


def norm_unit(u: str) -> str:
    u = re.sub(r"\s+", "", (u or "").lower())
    return UNIT_ALIASES.get(u, u)


def to_canonical(key: str, value: float, unit: str):
    c = BY_KEY[key]
    f = c["units"].get(norm_unit(unit))
    return None if f is None else value * f


PRETTY = {"gj": "GJ", "mwh": "MWh", "kwh": "kWh", "tj": "TJ", "mj": "MJ", "kl": "kL", "m3": "m3", "l": "L", "tco2e": "tCO2e",
          "ktco2e": "ktCO2e", "kgco2e": "kgCO2e", "tco2": "tCO2", "t": "t", "km": "km", "%": "%", "crore": "INR crore"}
