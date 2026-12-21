"""Validate the Excel RULA tables and update the dashboard JSON."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from openpyxl import load_workbook


MAX_SCORE = {"TABLE_A": 9, "TABLE_B": 9, "TABLE_C": 7}


def read_scores(sheet, table, maximum):
    inputs = table["inputs"]
    result = table["result"]
    width = len(inputs) + 1
    expected = {tuple(row[key] for key in inputs) for row in table["rows"]}
    actual = {}
    headers = [cell.value for cell in sheet[4][:width]]
    if headers != [*inputs, result]:
        raise ValueError(f"{sheet.title}: unexpected column headings")
    for number, cells in enumerate(sheet.iter_rows(min_row=5, max_col=width, values_only=True), 5):
        if all(value is None for value in cells):
            continue
        *scores, value = cells
        key = tuple(scores)
        if any(type(score) is not int for score in scores) or key not in expected or key in actual:
            raise ValueError(f"{sheet.title}, row {number}: invalid or duplicate input scores")
        if type(value) is not int or not 1 <= value <= maximum:
            raise ValueError(f"{sheet.title}, row {number}: enter a whole result from 1 to {maximum}")
        actual[key] = value
    if actual.keys() != expected:
        raise ValueError(f"{sheet.title}: {len(expected - actual.keys())} combinations missing")
    return actual


def import_tables(workbook_path, target):
    original = target.read_text(encoding="utf-8")
    tables = json.loads(original)
    workbook = load_workbook(workbook_path, read_only=False)
    changes = 0
    try:
        for name, maximum in MAX_SCORE.items():
            table = tables[name]
            scores = read_scores(workbook[name], table, maximum)
            for row in table["rows"]:
                key = tuple(row[label] for label in table["inputs"])
                result = table["result"]
                if row[result] != scores[key]:
                    row[result] = scores[key]
                    changes += 1
    finally:
        workbook.close()
    if changes:
        tables["Workbook import"] = "Custom lookup results imported from Excel."
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as output:
            pending = Path(output.name)
            json.dump(tables, output, ensure_ascii=False, indent=2)
            output.write("\n")
        try:
            pending.replace(target)
        finally:
            pending.unlink(missing_ok=True)
    return changes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--target", type=Path, default=Path(__file__).parent / "web" / "tables.json")
    args = parser.parse_args()
    try:
        count = import_tables(args.workbook, args.target)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"Import failed: {error}\n")
    print(f"{count} RULA lookup results updated.")
