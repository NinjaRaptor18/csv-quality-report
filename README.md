# CSV quality report

A dependency-free Python CLI for a UTF-8, comma-delimited CSV table with a header.
Requires Python 3.10 or newer. Uses only the standard library; no installation.

From this folder:

```powershell
python csv_quality.py example.csv
python csv_quality.py example.csv --format json
python -m unittest -v
```

The example has **4 data rows**:

| Column | Missing | Distinct |
| --- | ---: | ---: |
| name | 0 | 4 |
| city | 1 | 2 |
| score | 1 | 2 |

JSON has the shape:

```json
{"rows": 4, "columns": [{"name": "name", "missing": 0, "distinct": 4}]}
```

The illustrated column list is shortened; actual output includes every column
in input order. Reports go to stdout; errors go to stderr. Exit status is 0 for
success, 1 for input/output errors, and 2 for command usage errors. To save JSON:

```powershell
python csv_quality.py example.csv --format json > report.json
```

## Counting rules

- Rows exclude the required header. A header-only file has zero data rows.
- Empty and whitespace-only cells are missing, including quoted empty strings.
- Distinct counts exclude missing cells. Other values are exact, case-sensitive
  strings: `1`, `01`, and ` 1 ` differ. `NA`, `null`, and `0` are ordinary values.
- Headers must be nonempty after whitespace checking and exactly unique.
  Names otherwise retain their original case and whitespace.

## Validation and limits

Supports UTF-8 with or without a BOM, LF/CRLF/CR line endings, double-quoted
fields, doubled quote escapes, commas and line breaks inside quoted fields.
Rejects malformed quotes, NUL characters, blank records, unequal field counts,
empty or duplicate headers, invalid encoding and unreadable paths. Errors use
physical line numbers where available; multiline record errors identify the
ending physical line. An invalid file produces no partial report.

The format is fixed: no delimiter detection, alternate encodings, backslash quote
escapes, stdin, type inference, schema checks or automatic repair. Whitespace
after a closing quote is rejected. No minimum column count can detect a file
that consistently uses a different delimiter: it may look like one column.
Rows are streamed, but exact distinct counting stores unique nonmissing values
in memory. Very high cardinality can exhaust memory. The standard `csv` field
size limit applies (typically 131,072 characters per field). Text output may be
wide for long headers, and the terminal must support the input's Unicode.

Tests cover counts, quoting, multiline fields, missing values, Unicode/BOM,
header-only tables, invalid inputs, CLI output and exit statuses. All temporary
test files are created and removed inside this project folder.
