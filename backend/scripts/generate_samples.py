"""Generates the SYNTHETIC sample dataset + ground truth. All values are invented for testing; conflicts are planted on purpose."""
import json
import os
import sys
from docx import Document
from openpyxl import Workbook
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "sample_data")
os.makedirs(OUT, exist_ok=True)
P = lambda f: os.path.join(OUT, f)  # noqa

PDF = "Acme_Sustainability_Report_FY2023-24.pdf"
XLS = "Acme_Energy_Water_Data.xlsx"
DOC = "Acme_Emissions_Note.docx"
SCAN = "Acme_Scanned_Waste_Note.pdf"
QN = "ESG_Questionnaire.xlsx"

lines = ["Acme Industries Ltd - Sustainability Report", "Reporting period: FY2023-24", "Environmental performance",
         "Total energy consumption: 540,000 GJ", "Water consumption: 82,500 kL", "Scope 1 emissions: 12,400 tCO2e",
         "Scope 2 location-based emissions: 28,900 tCO2e", "Scope 2 market-based emissions: 21,300 tCO2e",
         "Social and governance", "Women employees: 24.5 %", "Total employees: 4,200", "Lost time injuries: 6",
         "Independent directors: 50 %", "Revenue: 1,850 INR crore",
         "The Board has an ESG Committee chaired by an independent director.", "Prior year",
         "Total energy consumption (FY2022-23): 515,000 GJ", "Scope 1 emissions (FY2022-23): 11,900 tCO2e"]
c = canvas.Canvas(P(PDF), pagesize=A4)
y = 800
for l in lines:
    c.drawString(60, y, l)
    y -= 22
c.save()

wb = Workbook()
ws = wb.active
ws.title = "Facilities"
ws.append(["Facility", "Metric", "Unit", "FY2023-24", "FY2022-23"])
ws.append(["Pune Plant", "Energy consumption", "MWh", 90000, 86000])
ws.append([None, "Lost time injuries", "", 4, 3])
ws.merge_cells("A2:A3")
ws.append(["Chennai Plant", "Energy consumption", "MWh", 55000, 52000])
ws.append([None, "Lost time injuries", "", 2, 2])
ws.merge_cells("A4:A5")
hw = wb.create_sheet("Water_Data")
hw.append(["Metric", "Unit", "FY2023-24"])
hw.append(["Water consumption", "kL", 84000])
hw.sheet_state = "hidden"
ac = wb.create_sheet("Activity")
ac.append(["Activity", "Unit", "FY2023-24"])
for r in [("Diesel consumption", "kL", 2000), ("Natural gas consumption", "m3", 3500000), ("Purchased electricity", "MWh", 40700),
          ("Renewable electricity purchased", "MWh", 11000), ("Business travel", "km", 5200000)]:
    ac.append(list(r))
wb.save(P(XLS))

d = Document()
d.add_paragraph("Emissions inventory note")
d.add_paragraph("Reporting period: FY2023-24")
d.add_paragraph("Scope 1 emissions (estimated): 12,900 tCO2e")
d.add_paragraph("Scope 2 location-based emissions: 28.9 ktCO2e")
d.save(P(DOC))

img = Image.new("RGB", (1600, 700), "white")
dr = ImageDraw.Draw(img)
try:
    f = ImageFont.load_default(size=46)
except TypeError:
    f = ImageFont.load_default()
dr.text((60, 80), "Reporting period: FY2023-24", fill="black", font=f)
dr.text((60, 200), "Waste generated: 3,150 tonnes", fill="black", font=f)
img.save(P(SCAN), "PDF", resolution=150)

qs = [("Q1", "What was the total energy consumed by the organisation in FY2023-24?"),
      ("Q2", "Report your total water withdrawal/consumption for FY2023-24 (kL)."),
      ("Q3", "Provide gross direct (Scope 1) GHG emissions for FY2023-24."),
      ("Q4", "What are your Scope 2 market-based emissions for FY2023-24?"),
      ("Q5", "Share the percentage of women in your workforce."),
      ("Q6", "How many lost time injuries were recorded in the year?"),
      ("Q7", "What proportion of the board comprises independent directors?"),
      ("Q8", "Does the board have an ESG committee?"),
      ("Q9", "Total hazardous waste sent to landfill?"),
      ("Q10", "How many tCO2e of Scope 3 emissions were reported?"),
      ("Q11", "What is your Scope 2 location-based emissions figure for FY2023-24?"),
      ("Q12", "What was total energy consumption in FY2022-23?"),
      ("Q13", "Total number of employees?"),
      ("Q14", "Describe your anti-bribery training coverage for employees."),
      ("Q15", "What was the total waste generated in FY2023-24 (tonnes)?"),
      ("Q16", "How much diesel was consumed in FY2023-24?")]
qw = Workbook()
q = qw.active
q.title = "Questionnaire"
q.append(["Ref", "Question", "Answer"])
for r in qs:
    q.append(list(r))
qw.save(P(QN))

T = "2023-24"
gt = dict(
    extraction=[
        dict(doc=PDF, key="energy_consumption", value=540000, year=T, facility=None), dict(doc=PDF, key="water_consumption", value=82500, year=T, facility=None),
        dict(doc=PDF, key="scope1_emissions", value=12400, year=T, facility=None), dict(doc=PDF, key="scope2_location", value=28900, year=T, facility=None),
        dict(doc=PDF, key="scope2_market", value=21300, year=T, facility=None), dict(doc=PDF, key="female_employees_pct", value=24.5, year=T, facility=None),
        dict(doc=PDF, key="total_employees", value=4200, year=T, facility=None), dict(doc=PDF, key="lost_time_injuries", value=6, year=T, facility=None),
        dict(doc=PDF, key="board_independent_pct", value=50, year=T, facility=None), dict(doc=PDF, key="revenue", value=1850, year=T, facility=None),
        dict(doc=PDF, key="energy_consumption", value=515000, year="2022-23", facility=None), dict(doc=PDF, key="scope1_emissions", value=11900, year="2022-23", facility=None),
        dict(doc=XLS, key="energy_consumption", value=324000, year=T, facility="Pune Plant"), dict(doc=XLS, key="energy_consumption", value=309600, year="2022-23", facility="Pune Plant"),
        dict(doc=XLS, key="energy_consumption", value=198000, year=T, facility="Chennai Plant"), dict(doc=XLS, key="energy_consumption", value=187200, year="2022-23", facility="Chennai Plant"),
        dict(doc=XLS, key="lost_time_injuries", value=4, year=T, facility="Pune Plant"), dict(doc=XLS, key="lost_time_injuries", value=3, year="2022-23", facility="Pune Plant"),
        dict(doc=XLS, key="lost_time_injuries", value=2, year=T, facility="Chennai Plant"), dict(doc=XLS, key="lost_time_injuries", value=2, year="2022-23", facility="Chennai Plant"),
        dict(doc=XLS, key="water_consumption", value=84000, year=T, facility=None), dict(doc=XLS, key="diesel_consumption", value=2000000, year=T, facility=None),
        dict(doc=XLS, key="natural_gas", value=3500000, year=T, facility=None), dict(doc=XLS, key="purchased_electricity", value=40700000, year=T, facility=None),
        dict(doc=XLS, key="renewable_electricity", value=11000000, year=T, facility=None), dict(doc=XLS, key="business_travel", value=5200000, year=T, facility=None),
        dict(doc=DOC, key="scope1_emissions", value=12900, year=T, facility=None), dict(doc=DOC, key="scope2_location", value=28900, year=T, facility=None),
        dict(doc=SCAN, key="waste_generated", value=3150, year=T, facility=None)],
    conflicts=[dict(key="energy_consumption", year=T, kind="facility_discrepancy"), dict(key="energy_consumption", year="2022-23", kind="facility_discrepancy"),
               dict(key="water_consumption", year=T, kind="value_mismatch"), dict(key="scope1_emissions", year=T, kind="estimated_vs_actual")],
    questions=[
        dict(q=qs[0][1], status="needs_review"), dict(q=qs[1][1], status="needs_review"), dict(q=qs[2][1], status="needs_review"),
        dict(q=qs[3][1], status="answered", value=21300), dict(q=qs[4][1], status="answered", value=24.5), dict(q=qs[5][1], status="answered", value=6),
        dict(q=qs[6][1], status="answered", value=50), dict(q=qs[7][1], status="needs_review", evidence_contains="ESG Committee"),
        dict(q=qs[8][1], status="unanswered"), dict(q=qs[9][1], status="unanswered"), dict(q=qs[10][1], status="answered", value=28900),
        dict(q=qs[11][1], status="needs_review"), dict(q=qs[12][1], status="answered", value=4200), dict(q=qs[13][1], status="unanswered"),
        dict(q=qs[14][1], status="answered", value=3150), dict(q=qs[15][1], status="answered", value=2000000)],
    calculations=[dict(name="Scope 1 emissions (calculated)", year=T, value=12360.0), dict(name="Scope 2 location-based (calculated)", year=T, value=28897.0),
                  dict(name="Scope 2 market-based (calculated)", year=T, value=21087.0), dict(name="Scope 3 - business travel only (calculated)", year=T, value=780.0)],
    note="SYNTHETIC dataset authored by the developer; scores measure regression on this set, not real-world accuracy.")
json.dump(gt, open(P("ground_truth.json"), "w"), indent=1)
print("generated", sorted(os.listdir(OUT)))
