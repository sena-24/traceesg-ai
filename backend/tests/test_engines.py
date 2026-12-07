import pytest
from app import calculation as calc
from app.catalog import to_canonical
from app.extraction import extract_metrics, find_year, parse_file
from app.questionnaire import map_question


def ex(text, **kw):
    return extract_metrics([dict(text=text, location="t", **kw)])


def test_unit_conversion():
    assert to_canonical("energy_consumption", 1, "MWh") == pytest.approx(3.6)
    assert to_canonical("scope1_emissions", 2, "ktCO2e") == 2000
    assert to_canonical("water_consumption", 1000, "L") == 1
    assert to_canonical("energy_consumption", 1, "bogus") is None


def test_extract_value_unit_year_estimated():
    m = ex("Scope 1 emissions (estimated): 12,900 tonnes CO2e for FY2023-24")[0]
    assert (m["key"], m["norm_value"], m["year"], m["estimated"]) == ("scope1_emissions", 12900, "2023-24", True)


def test_year_not_taken_as_value_and_label_digits_ignored():
    m = ex("Scope 2 location-based emissions: 28.9 ktCO2e for FY2023-24.")[0]
    assert m["key"] == "scope2_location" and m["norm_value"] == pytest.approx(28900)


def test_exclusion_prevents_wrong_waste_match():
    assert ex("Hazardous waste to landfill 40 tonnes") == []
    assert map_question("Total hazardous waste sent to landfill?")[0] is None


def test_no_unit_means_no_metric():
    assert ex("Total energy consumption: n/a") == []


def test_scope2_qualifier():
    assert ex("Scope 2 emissions (market-based): 100 tCO2e")[0]["key"] == "scope2_market"


def test_find_year_variants():
    assert find_year("FY2023-24") == "2023-24" and find_year("for 2022") == "2022" and find_year("2,000 kL") is None


def test_calc_numbers():
    assert calc.scope1(2_000_000, 3_500_000) == pytest.approx(12360)
    assert calc.scope2_location(40_700_000) == pytest.approx(28897)
    assert calc.scope2_market(40_700_000, 11_000_000) == pytest.approx(21087)
    assert calc.intensity(100, 50) == 2
    with pytest.raises(ZeroDivisionError):
        calc.intensity(1, 0)


def test_empty_and_malformed_files(tmp_path):
    p = tmp_path / "bad.pdf"
    p.write_bytes(b"not a pdf")
    with pytest.raises(Exception):
        parse_file(str(p), "pdf")
    t = tmp_path / "e.txt"
    t.write_text("")
    with pytest.raises(ValueError):
        parse_file(str(t), "txt")


def test_formula_without_cache_is_warned(tmp_path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["Metric", "Unit", "FY2023-24"])
    ws.append(["Water consumption", "kL", "=1000+500"])
    ws.append(["Waste generated", "t", 12])
    wb.save(tmp_path / "f.xlsx")
    chunks, warnings, _ = parse_file(str(tmp_path / "f.xlsx"), "xlsx")
    assert any("formula" in w for w in warnings)
    assert [c["text"] for c in chunks] == ["Waste generated | 12 t"]
