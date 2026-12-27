"""match <in.csv> <out.csv>: adds oushodh_uuid, match_status and candidates to a stock list."""

import os
import sys

from oushodh import Oushodh, OushodhError

from .migrate import migrate

NO_KEY = "Set OUSHODH_API_KEY in .env, then start again. Get a free key: https://app.oushodh.dev/keys"


def make_client():
    """None without a key. Nobody waits for a page here, so the SDK may wait the whole Retry-After of a rate_limited."""
    if not os.environ.get("OUSHODH_API_KEY"):
        return None
    base_url = os.environ.get("OUSHODH_BASE_URL") or "https://api.oushodh.dev"
    return Oushodh(base_url=base_url, timeout=8.0, max_retries=5)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: match <in.csv> <out.csv>", file=sys.stderr)
        return 2
    source, output = argv
    client = make_client()
    if client is None:
        print(NO_KEY, file=sys.stderr)
        return 1

    try:
        counts = migrate(client, source, output, print)
    except OushodhError as error:
        reason = f"{error.message} (status {error.status}, code {error.code})" if error.status else error.message
    except (OSError, ValueError) as error:
        reason = str(error)
    except KeyboardInterrupt:
        reason = "you pressed Ctrl+C"
    else:
        print(f"\nmatched {counts['matched']}, review {counts['review']}, none {counts['none']}")
        print(f"copied from an earlier run: {counts['copied']}")
        print(f'The result is in {output}. A person picks one of the candidates for each "review" row.')
        return 0

    print(f"Stopped: {reason}", file=sys.stderr)
    if os.path.exists(output):
        print(f"The rows that are done are in {output}. Run the same command again to carry on.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
