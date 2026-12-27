# Rules for AI tools

A Python command, run with uv, that matches a stock list to Oushodh medicine IDs. Read `README.md` first.

- Call the API with the official SDK, `oushodh` (https://oushodh.dev/docs/sdks), through `make_client()` in `cli.py`. No own HTTP client and no own retries.
- Never write `OUSHODH_API_KEY` to a file, the output or the log.
- The output holds the `uuid` and our own columns. Never copy a name, a generic name or a price from an answer into it.
- Never take the first result because it ranks first. One fit is `matched`, several are `review`, none is `none`.
- Never match on a close spelling: a similar name can be a different medicine.
- Search each row. Never page through the whole list: no `medicines()` or `manufacturers()`.
- Keep the output after every row, so a stopped run can carry on. Do not retry `quota_exceeded` or a `daily_*` code.
- Write "manufacturer" in text. The CSV column is `maker`. Fields are listed at https://oushodh.dev/docs/get-a-medicine: do not invent one.

Commands: `uv run --env-file .env match <in.csv> <out.csv>`, `uv run pytest` (no network), `uvx ruff@0.17.4 check`.
