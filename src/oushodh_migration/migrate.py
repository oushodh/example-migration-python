"""Reads the stock list, and writes it back with the three match columns."""

import csv
import os

from .matching import match_row

NEEDED = ("sku", "brand", "strength", "form", "manufacturer")
ADDED = ("oushodh_uuid", "match_status", "candidates")


def read_csv(path):
    # utf-8-sig: Excel puts a mark before the first column name, which would hide it.
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, restval="")
        try:
            return list(reader.fieldnames or []), list(reader)
        except UnicodeDecodeError:
            raise ValueError(f'{path} is not in UTF-8. Save it as "CSV UTF-8".') from None


def write_csv(path, fields, rows):
    """Writes beside the file, then replaces it, so a stop in the middle never loses the rows that are done."""
    with open(f"{path}.tmp", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(f"{path}.tmp", path)


def check(path, fields, rows):
    missing = [name for name in NEEDED if name not in fields]
    if missing:
        raise ValueError(f"{path} has no column {', '.join(missing)}.")
    seen = set()
    for number, row in enumerate(rows, 1):
        if None in row:
            raise ValueError(f"Row {number} of {path} has more cells than the header.")
        # The SKU says which rows are done, so two rows cannot share one.
        if not row["sku"].strip() or row["sku"] in seen:
            raise ValueError(f"Row {number} of {path} needs a SKU of its own.")
        seen.add(row["sku"])


def migrate(client, source, output, log=lambda line: None):
    """Rows that are in the output file already, by SKU, are copied without a new search."""
    fields, rows = read_csv(source)
    check(source, fields, rows)
    out_fields = [*(name for name in fields if name not in ADDED), *ADDED]
    done = {}
    if os.path.exists(output):
        done_fields, done_rows = read_csv(output)
        if done_fields != out_fields:
            raise ValueError(f"{output} has other columns than this list. Delete it, or choose another name.")
        done = {row["sku"]: row for row in done_rows}

    counts = {"matched": 0, "review": 0, "none": 0, "copied": 0}
    for number, row in enumerate(rows, 1):
        if row["sku"] in done:
            counts["copied"] += 1
            continue
        status, found = match_row(client, row)
        done[row["sku"]] = {
            **row,
            "oushodh_uuid": found[0] if status == "matched" else "",
            "match_status": status,
            "candidates": " ".join(found) if status == "review" else "",
        }
        counts[status] += 1
        write_csv(output, out_fields, [done[r["sku"]] for r in rows if r["sku"] in done])
        many = f", {len(found)} candidates" if status == "review" else ""
        log(f"{number} of {len(rows)}  {row['sku']} {row['brand']}: {status}{many}")
    return counts
