"""match <in.csv> <out.csv>: add oushodh_uuid, match_status and candidates to a stock list."""

import csv
import os
import sys

from oushodh import Oushodh, OushodhError

from .matching import match_row

DEFAULT_BASE_URL = "https://api.oushodh.dev"


def make_client():
    """The key comes from OUSHODH_API_KEY. The SDK waits and retries on 429 rate_limited by itself."""
    return Oushodh(base_url=os.environ.get("OUSHODH_BASE_URL") or DEFAULT_BASE_URL, max_retries=5)


def run(client, src, out):
    with open(src, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    done = {}
    if os.path.exists(out):
        with open(out, newline="", encoding="utf-8") as f:
            done = {r["sku"]: r for r in csv.DictReader(f)}

    fields = list(rows[0]) + ["oushodh_uuid", "match_status", "candidates"]
    counts = {"matched": 0, "review": 0, "none": 0}

    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in rows:
            if row["sku"] in done:  # matched on an earlier run: no new search
                w.writerow(done[row["sku"]])
                counts[done[row["sku"]]["match_status"]] += 1
                continue
            status, found = match_row(client, row)
            counts[status] += 1
            w.writerow({
                **row,
                "oushodh_uuid": found[0] if status == "matched" else "",
                "match_status": status,
                "candidates": " ".join(found) if status == "review" else "",
            })
            f.flush()

    return counts


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: match <in.csv> <out.csv>", file=sys.stderr)
        return 2
    try:
        counts = run(make_client(), *argv)
    except OushodhError as error:
        print(f"Oushodh error: {error.message} (status {error.status})", file=sys.stderr)
        return 1
    print(f"matched {counts['matched']}, review {counts['review']}, none {counts['none']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
