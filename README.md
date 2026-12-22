# Oushodh example: migrate a stock list to Oushodh IDs

This example takes a CSV stock list from a pharmacy and finds the Oushodh medicine for each row. It writes the
list back with the medicine `uuid`, a match status and, when a row is unclear, the uuids of the candidates. Your
own data stays in your own list. Oushodh only adds the key to join on.

This is an example, not production software. The data describes medicines. It is not medical advice.

## Rules it shows

- The key stays on the server. It is read from `OUSHODH_API_KEY` and never written to a file.
- Store IDs, not answers. The output holds the `uuid` only: no generic name, price or brand copied from the API.
- The matching rule. Search the brand, 10 rows a page. Search lists the exact brand first, so the next page is
  read only while the last row still has that brand. Keep answers whose brand, strength, dosage form and maker fit.
  Brand, strength and form are compared with spaces and case removed. Short forms (Tab, Cap, Syp, Susp, Inj) are
  expanded first. The maker is compared by "starts with". Exactly one fit is `matched`, several is `review`,
  none is `none`. The first result is never taken only because it ranks first.
- Errors and limits. The SDK waits and retries when the API answers `429 rate_limited` (here `max_retries=5`). Any
  other API error, a used-up daily or monthly limit included, stops the command with a short
  message, and a rerun carries on where it stopped.

## Setup

You need [uv](https://docs.astral.sh/uv/) and Python 3.10 or newer. `uv run` installs the pinned packages the first time.

```sh
export OUSHODH_API_KEY=oush_...    # a free test key from https://app.oushodh.dev/sign-up
# optional: export OUSHODH_BASE_URL=http://localhost:8789
```

`.env.example` lists the variables. The command does not read `.env` files: export them in your shell.

| Variable | Meaning |
|---|---|
| `OUSHODH_API_KEY` | Your key. Required. Keep it on the server. |
| `OUSHODH_BASE_URL` | Optional. Default `https://api.oushodh.dev`. |

## Run

```sh
uv run match data/stock-list.csv out.csv
```

It prints a line such as `matched 13, review 2, none 5`. `out.csv` has the input columns plus `oushodh_uuid`,
`match_status` and `candidates` (space-separated uuids, `review` rows only).

The command can be run again. Rows whose `sku` is already in `out.csv` are copied without a new search.
Delete `out.csv` to start again.

## The sample list

`data/stock-list.csv` is the input. `data/stock-list-matched.example.csv` is the result as of 30 November 2026.
Results change as the data changes, so a later run may differ.

| SKU | Row | Why |
|---|---|---|
| 1001 to 1005, 1007 to 1009, 1011 to 1015 | Matched | One medicine fits. Spacing and case do not matter (`120mg/5ml`, `NAPA ONE`). `Tab`, `Cap`, `Syp` and `Susp` are your own short forms. |
| 1006 Napa Extend | None | The form in the data is "Tablet (Extended Release)", so `Tab` does not fit. |
| 1010 Monas | None | The maker in the data is "The ACME Laboratories Ltd.". "ACME" does not start it. |
| 1016 Singlin | Review | Two medicines fit. A person picks one from `candidates`. |
| 1017 Sekl0 | None | Misspelled. No brand matches. |
| 1018 Paracetamol | Review | A generic name with no maker. Many medicines fit. |
| 1019, 1020 | None | Not medicines. |

## Tests

```sh
uv run pytest
```

The tests use a fake client in place of the SDK. They need no network and no key.

## Links

- Integration guide: https://oushodh.dev/docs/integration
- Migrating a stock list: https://oushodh.dev/docs/integration/migrate
- Terms of use: https://oushodh.dev/terms-of-use
- The SDK: https://github.com/oushodh/oushodh-python

## Licence

MIT. See [LICENSE](LICENSE).
