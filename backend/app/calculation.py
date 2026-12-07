"""Deterministic ESG calculation engine with versioned, referenced emission factors."""
import json
import os
from .analysis import consolidated, rel
from .models import Calculation, Conflict, Metric

METHOD_VERSION = "calc-1.0"
_F = json.load(open(os.path.join(os.path.dirname(__file__), "data", "emission_factors.json")))
FACTOR_VERSION, FACTORS = _F["version"], _F["factors"]
TOL_CALC = 0.05


def scope1(diesel_l=0.0, gas_m3=0.0):
    return (diesel_l * FACTORS["diesel"]["value"] + gas_m3 * FACTORS["natural_gas"]["value"]) / 1000.0


def scope2_location(kwh):
    return kwh * FACTORS["grid_electricity"]["value"] / 1000.0


def scope2_market(kwh, renewable_kwh=0.0):
    return max(kwh - renewable_kwh, 0.0) * FACTORS["residual_mix"]["value"] / 1000.0


def scope3_business_travel(km):
    return km * FACTORS["business_travel"]["value"] / 1000.0


def intensity(numerator, revenue_crore):
    if not revenue_crore:
        raise ZeroDivisionError("revenue is zero or missing")
    return numerator / revenue_crore


def run_calculations(db, org_id, run_id=None):
    cons = consolidated(db, org_id)
    db.query(Calculation).filter_by(org_id=org_id).delete()
    years = sorted({y for k in ("diesel_consumption", "natural_gas", "purchased_electricity", "business_travel", "revenue",
                                "energy_consumption", "water_consumption", "scope1_emissions", "scope2_location") for y in cons.get(k, {})
                    if y}, key=str)
    recs, skipped, mismatches = [], [], 0

    def usable(key, y):
        i = cons.get(key, {}).get(y)
        return i if i and i["value"] is not None and i["status"] != "conflict" else None

    def add(name, scope, y, res, unit, formula, inputs, factors, note=""):
        db.add(Calculation(org_id=org_id, run_id=run_id, name=name, scope=scope, year=y, result=round(res, 4), unit=unit,
                           formula=formula, inputs=inputs, factors=factors, method_version=METHOD_VERSION,
                           factor_version=FACTOR_VERSION, note=note))
        recs.append(name)

    def compare(key, y, calc):
        nonlocal mismatches
        rep = usable(key, y)
        if not rep:
            return
        if rel(calc, rep["value"]) > TOL_CALC:
            sig = f"{key}|{y}|None|calculated_vs_reported|{','.join(map(str, sorted(rep['metric_ids'])))}"
            if not db.query(Conflict).filter_by(org_id=org_id, signature=sig).first():
                db.add(Conflict(org_id=org_id, signature=sig, metric_key=key, year=y, kind="calculated_vs_reported",
                                description=f"{rep['metric'].label} ({y}): reported {rep['value']:,.2f} tCO2e vs calculated from activity data "
                                            f"{calc:,.2f} tCO2e ({rel(calc, rep['value']) * 100:.1f}% difference, tolerance {TOL_CALC * 100:.0f}%)",
                                metric_ids=rep["metric_ids"], status="open"))
                mismatches += 1

    for y in years:
        d, g, e, r, bt, rev = (usable(k, y) for k in ("diesel_consumption", "natural_gas", "purchased_electricity",
                                                      "renewable_electricity", "business_travel", "revenue"))
        r = usable("renewable_electricity", y)
        s1 = s2l = None
        if d or g:
            dv, gv = (d["value"] if d else 0.0), (g["value"] if g else 0.0)
            s1 = scope1(dv, gv)
            inc = [n for n, x in (("diesel", d), ("natural gas", g)) if x]
            add("Scope 1 emissions (calculated)", "scope1", y, s1, "tCO2e", "diesel_L x EF_diesel + gas_m3 x EF_gas",
                dict(diesel_l=dv, gas_m3=gv), {k: FACTORS[k] for k in ("diesel", "natural_gas")}, f"Fuels included: {', '.join(inc)}")
            compare("scope1_emissions", y, s1)
        if e:
            s2l = scope2_location(e["value"])
            add("Scope 2 location-based (calculated)", "scope2", y, s2l, "tCO2e", "purchased_kWh x EF_grid",
                dict(purchased_kwh=e["value"]), {"grid_electricity": FACTORS["grid_electricity"]})
            compare("scope2_location", y, s2l)
            rk = r["value"] if r else 0.0
            s2m = scope2_market(e["value"], rk)
            add("Scope 2 market-based (calculated)", "scope2", y, s2m, "tCO2e", "(purchased_kWh - renewable_kWh) x EF_residual",
                dict(purchased_kwh=e["value"], renewable_kwh=rk), {"residual_mix": FACTORS["residual_mix"]},
                "" if r else "No renewable/market instrument data found; equals location-based")
            compare("scope2_market", y, s2m)
        if bt:
            add("Scope 3 - business travel only (calculated)", "scope3", y, scope3_business_travel(bt["value"]), "tCO2e",
                "km x EF_travel", dict(km=bt["value"]), {"business_travel": FACTORS["business_travel"]},
                "PARTIAL: only category 6 (business travel); not a full Scope 3 inventory")
        if rev:
            num = None
            rs1, rs2 = usable("scope1_emissions", y), usable("scope2_location", y)
            if (rs1 or s1 is not None) and (rs2 or s2l is not None):
                a = rs1["value"] if rs1 else s1
                b = rs2["value"] if rs2 else s2l
                add("Carbon intensity (Scope 1+2 location)", "intensity", y, intensity(a + b, rev["value"]), "tCO2e / INR crore",
                    "(scope1 + scope2_location) / revenue", dict(scope1=a, scope2_location=b, revenue_crore=rev["value"]), {},
                    "Uses reported values where available, otherwise calculated")
            else:
                skipped.append(f"carbon intensity {y}: scope 1/2 unavailable")
            for k, nm, u in (("energy_consumption", "Energy intensity", "GJ / INR crore"), ("water_consumption", "Water intensity", "kL / INR crore")):
                v = usable(k, y)
                if v:
                    add(nm, "intensity", y, intensity(v["value"], rev["value"]), u, f"{k} / revenue",
                        {k: v["value"], "revenue_crore": rev["value"]}, {})
                else:
                    skipped.append(f"{nm.lower()} {y}: {k} missing or in unresolved conflict")
        else:
            skipped.append(f"intensity KPIs {y}: revenue missing")
    db.flush()
    return dict(calculations=len(recs), skipped=skipped, new_mismatches=mismatches, factor_version=FACTOR_VERSION)
