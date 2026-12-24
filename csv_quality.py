"""Report basic quality metrics for a UTF-8, comma-delimited CSV file."""

import argparse
import csv
import json
import sys
from pathlib import Path


class CsvQualityError(ValueError):
    """An input file cannot be read as a supported CSV table."""


def _checked_lines(stream):
    """Check quote placement; csv.reader handles field decoding."""
    state = "start"
    for line_number, line in enumerate(stream, 1):
        for char in line:
            if char == "\0":
                raise CsvQualityError(f"line {line_number}: NUL character is not supported")
            if state == "quoted":
                if char == '"':
                    state = "closed"
            elif state == "closed":
                if char == '"':
                    state = "quoted"
                elif char in ",\r\n":
                    state = "start"
                else:
                    raise CsvQualityError(
                        f"line {line_number}: unexpected character after closing quote"
                    )
            elif char == '"':
                if state != "start":
                    raise CsvQualityError(f"line {line_number}: quote inside unquoted field")
                state = "quoted"
            elif char in ",\r\n":
                state = "start"
            else:
                state = "unquoted"
        yield line


def summarize_csv(path):
    """Count data rows, missing cells and distinct nonmissing strings."""
    reader = None
    try:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(_checked_lines(stream), strict=True)
            header = next(reader, None)
            if header is None:
                raise CsvQualityError("file is empty; a header row is required")
            if not header or any(not name.strip() for name in header):
                raise CsvQualityError("header names must be nonempty")
            if len(set(header)) != len(header):
                raise CsvQualityError("header names must be unique")

            missing = [0] * len(header)
            distinct = [set() for _ in header]
            rows = 0
            for row in reader:
                if len(row) != len(header):
                    raise CsvQualityError(
                        f"line {reader.line_num}: expected {len(header)} fields, "
                        f"found {len(row)} (data row {rows + 1})"
                    )
                rows += 1
                for index, value in enumerate(row):
                    if not value.strip():
                        missing[index] += 1
                    else:
                        distinct[index].add(value)

            return {
                "rows": rows,
                "columns": [
                    {"name": name, "missing": missing[index], "distinct": len(distinct[index])}
                    for index, name in enumerate(header)
                ],
            }
    except csv.Error as exc:
        line = reader.line_num if reader is not None else 0
        raise CsvQualityError(f"line {line}: invalid CSV: {exc}") from exc
    except UnicodeError as exc:
        raise CsvQualityError("file must be UTF-8 text (an optional UTF-8 BOM is allowed)") from exc
    except OSError as exc:
        raise CsvQualityError(f"cannot read {str(path)!r}: {exc.strerror or exc}") from exc


def format_text(report):
    """Build a compact table, escaping control characters in column names."""
    names = [json.dumps(column["name"], ensure_ascii=False) for column in report["columns"]]
    width = max([len("Column")] + [len(name) for name in names])
    lines = [
        f"Rows: {report['rows']}",
        f"Columns: {len(report['columns'])}",
        "",
        f"{'Column':<{width}}  {'Missing':>7}  {'Distinct':>8}",
        f"{'-' * width}  {'-' * 7}  {'-' * 8}",
    ]
    for name, column in zip(names, report["columns"]):
        lines.append(f"{name:<{width}}  {column['missing']:>7}  {column['distinct']:>8}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Report row counts, missing cells and distinct values in a CSV file."
    )
    parser.add_argument("file", type=Path, help="UTF-8 CSV file with a header row")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="output format (default: text)")
    args = parser.parse_args(argv)
    try:
        report = summarize_csv(args.file)
    except CsvQualityError as exc:
        print(f"csv-quality: error: {exc}", file=sys.stderr)
        return 1
    output = json.dumps(report, indent=2, ensure_ascii=False) if args.format == "json" else format_text(report)
    try:
        print(output)
    except (OSError, UnicodeError) as exc:
        print(f"csv-quality: error: cannot write output: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
