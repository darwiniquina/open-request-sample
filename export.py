import csv
import os
import sys

PAGES = {
    "/requests": {
        "items": [
            {"id": "R1", "title": "Check meter", "status": "open"},
            {"id": "R2", "title": "Close ticket", "status": "closed"},
        ],
        "next": "/requests?page=2",
    },
    "/requests?page=2": {
        "items": [
            {"id": "R1", "title": "Updated title", "status": "open"},
            {"id": "R3", "title": "Review pump, then log", "status": "open"},
        ],
        "next": None,
    },
}


def mock_api(path):
    """Returns (status_code, json) for a path, like a real GET would."""
    if path in PAGES:
        return 200, PAGES[path]
    return 404, {}


class PageError(Exception):
    pass


def fetch_open(api):
    """Follows `next` from /requests and returns open records, first seen wins."""
    path, seen, rows, fetched = "/requests", set(), [], set()
    while path is not None:
        if path in fetched:
            raise PageError(f"{path} was already fetched, `next` links form a loop")
        fetched.add(path)
        status, page = api(path)
        if status != 200:
            raise PageError(f"{path} returned {status}")
        # Fail loudly: silently skipping a bad open record would hide a request.
        try:
            for item in page["items"]:
                # Filter before deduping so a closed R1 never hides a later open R1.
                if item.get("status") == "open" and item["id"] not in seen:
                    seen.add(item["id"])
                    rows.append((item["id"], item["title"]))
            path = page["next"]
        except (KeyError, TypeError, AttributeError):
            raise PageError(f"{path} has a malformed page or record") from None
    return rows


def write_csv(rows, out="open_requests.csv"):
    # Write beside the target, then swap, so a crash never leaves a half-written CSV.
    tmp = out + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "title"])
        writer.writerows(rows)
    os.replace(tmp, out)


def main(api=mock_api, out="open_requests.csv"):
    try:
        rows = fetch_open(api)
    except PageError as e:
        print(e, file=sys.stderr)
        return 1
    try:
        write_csv(rows, out)
    except OSError as e:
        # Typically the CSV is open in Excel on Windows, so the swap is refused.
        print(f"could not write {out}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
