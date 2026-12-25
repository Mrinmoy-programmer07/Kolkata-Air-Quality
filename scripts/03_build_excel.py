"""Step 5: build the Excel summary from the database.

Usage: python scripts/03_build_excel.py
Then run scripts/04_add_pivots.ps1, which needs Excel, to add the PivotTables.
"""
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "excel" / "kolkata_air_quality.xlsx"
FONT, HEADER = "Arial", PatternFill("solid", fgColor="E8F1FC")

DATA_SQL = """
SELECT r.date, CAST(substr(r.date, 1, 4) AS INTEGER) AS year, CAST(substr(r.date, 6, 2) AS INTEGER) AS month,
       s.name AS station, r.pm25, r.pm10,
       r.date IN (SELECT date FROM common_days) AS all_seven, r.fixed_ratio AS calculated
FROM readings r JOIN stations s ON s.station_id = r.station_id
WHERE r.date >= '2020-01-01' AND r.pm25 IS NOT NULL
ORDER BY r.date, s.name"""
CITY_SQL = """
SELECT c.date, CAST(substr(c.date, 1, 4) AS INTEGER) AS year, CAST(substr(c.date, 6, 2) AS INTEGER) AS month,
       c.pm25, c.stations, substr(c.date, 6) <= '12-15' AS same_dates,
       w.temperature_c, w.humidity_pct, w.rain_mm, w.wind_kmh
FROM city_daily c JOIN weather w ON w.date = c.date
ORDER BY c.date"""
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def write_table(sheet, headers, rows, first_row=1):
    for col, text in enumerate(headers, 1):
        cell = sheet.cell(first_row, col, text)
        cell.font, cell.fill = Font(name=FONT, size=10, bold=True), HEADER
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for r, row in enumerate(rows, first_row + 1):
        for col, value in enumerate(row, 1):
            sheet.cell(r, col, value).font = Font(name=FONT, size=10)


def set_widths(sheet, widths):
    for col, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(col)].width = width


def main():
    database = ROOT / "data" / "clean" / "air_quality.db"
    if not database.exists():  # connecting would create an empty one
        raise SystemExit("No database yet. Run scripts/02_build_database.py first.")
    with closing(sqlite3.connect(database)) as db:
        data, city = pd.read_sql(DATA_SQL, db), pd.read_sql(CITY_SQL, db)
    for table in (data, city):
        table["date"] = pd.to_datetime(table["date"]).dt.date
    book = Workbook()
    summary, data_sheet, city_sheet = book.active, book.create_sheet("Data"), book.create_sheet("City days")
    summary.title = "Summary"

    rows = [[*row, f"=IF(E{i}>Summary!$B$4,1,0)"] for i, row in enumerate(data.itertuples(index=False), 2)]
    write_table(data_sheet, ["Date", "Year", "Month", "Station", "PM2.5", "PM10", "All seven stations", "Calculated PM2.5", "Over limit"], rows)
    set_widths(data_sheet, [12, 8, 8, 18, 9, 9, 12, 12, 10])
    write_table(city_sheet, ["Date", "Year", "Month", "PM2.5", "Stations", "1 Jan to 15 Dec", "Temperature (°C)", "Humidity (%)", "Rain (mm)", "Wind (km/h)"], city.itertuples(index=False))
    set_widths(city_sheet, [12, 8, 8, 9, 10, 12, 14, 12, 10, 12])
    for sheet in (data_sheet, city_sheet):
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet["A"][1:]:
            cell.number_format = "dd mmm yyyy"
    for cell in city_sheet["D"][1:]:
        cell.number_format = "0.00"  # full value kept, so days just over the limit still count

    d, c = len(data) + 1, len(city) + 1
    summary["A1"], summary["A2"] = "Kolkata air quality summary", "PM2.5 and PM10 in micrograms per cubic metre, 1 Jan 2020 to 15 Dec 2026"
    summary["A4"], summary["B4"], summary["C4"] = "PM2.5 daily limit", 60, "India's 24-hour standard (NAAQS 2009). Change it and the day counts update."

    summary["A6"] = "City average PM2.5 by month and year, on days with at least 5 stations"
    years = sorted(int(y) for y in city["year"].unique())
    in_year = f"'City days'!$B$2:$B${c},{{col}}$7,'City days'!$F$2:$F${c},1"
    columns = [get_column_letter(i) for i in range(2, 2 + len(years))]
    grid = [[name, *(f"=AVERAGEIFS('City days'!$D$2:$D${c},{in_year.format(col=col)},'City days'!$C$2:$C${c},{m})" for col in columns)]
            for m, name in enumerate(MONTHS, 1)]
    grid.append(["Average of months", *(f"=AVERAGE({col}8:{col}19)" for col in columns)])
    grid.append(["Days over limit", *(f"=COUNTIFS({in_year.format(col=col)},'City days'!$D$2:$D${c},\">\"&$B$4)" for col in columns)])
    grid.append(["Days with data", *(f"=COUNTIFS({in_year.format(col=col)})" for col in columns)])
    write_table(summary, ["Month", *years], grid, first_row=7)
    summary["A23"] = "December uses 1 to 15 December in every year, because the 2026 data stops there."

    summary["A25"] = "Stations, on days when all seven have data"
    stations = data[data["all_seven"] == 1].groupby("station")["pm25"].mean().sort_values(ascending=False).index
    same = f"Data!$D$2:$D${d},$A{{r}},Data!$G$2:$G${d},1"
    write_table(summary, ["Station", "Average PM2.5", "Average PM10", "Days over limit", "Days compared"], [
        [name, f"=AVERAGEIFS(Data!$E$2:$E${d},{same.format(r=r)})", f"=AVERAGEIFS(Data!$F$2:$F${d},{same.format(r=r)})",
         f"=COUNTIFS({same.format(r=r)},Data!$E$2:$E${d},\">\"&$B$4)", f"=COUNTIFS({same.format(r=r)})"]
        for r, name in enumerate(stations, 27)], first_row=26)
    summary["A35"] = "Sources: Central Pollution Control Board, republished by india-cpcb-aqi (ODbL), and Open-Meteo. Cleaning rules are in the README."

    for address in ("A1", "A6", "A25"):
        summary[address].font = Font(name=FONT, size=14 if address == "A1" else 11, bold=True)
    for address in ("A2", "C4", "A23", "A35"):
        summary[address].font = Font(name=FONT, size=10, color="666666")
    summary["A4"].font = Font(name=FONT, size=10)
    summary["B4"].font, summary["B4"].fill = Font(name=FONT, size=10, color="0000FF"), PatternFill("solid", fgColor="FFFF00")
    for r in [*range(8, 21), *range(27, 34)]:
        for col in range(2, 2 + len(years) if r < 21 else 4):
            summary.cell(r, col).number_format = "0.0"
    for col in range(1, 2 + len(years)):
        summary.cell(20, col).font = Font(name=FONT, size=10, bold=True)
    set_widths(summary, [20, *[14] * len(years)])
    summary.sheet_view.showGridLines = False
    TARGET.parent.mkdir(exist_ok=True)
    book.save(TARGET)
    print(f"Saved {TARGET.name}: {len(data)} station-days, {len(city)} city days")


if __name__ == "__main__":
    main()
