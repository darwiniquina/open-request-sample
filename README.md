# Open requests export

Reads the mock paginated `/requests` API, keeps records with status exactly `open`,
dedupes by `id` (first open occurrence wins, order preserved) and writes
`open_requests.csv` with columns `id,title`. Python 3, standard library only.

## Run

```
python export.py
```

Writes `open_requests.csv`:

```
id,title
R1,Check meter
R3,"Review pump, then log"
```

If any page returns a non-200 status, it prints the failing path and status to
stderr (for example `/requests?page=2 returned 503`), exits with code 1 and leaves
any existing CSV untouched.

## Checks

```
python -m unittest -v
```

1. `test_expected_csv`: the CSV matches the output above.
2. `test_page_2_503_leaves_existing_csv_untouched`: page 2 returns 503, the exit
   code is 1, stderr names the path and status, and an existing CSV is unchanged.
3. `test_filter_dedupe_and_quoting`: only status exactly `open` is kept (`Open`,
   `OPEN`, ` open` and a missing status are not), the first open occurrence of an
   id wins in first-seen order, and commas and quotes in titles are escaped.
4. Three failure checks, each exiting 1 with a message and leaving an existing CSV
   unchanged: a `next` link loop, an open record missing `title`, and a CSV that
   cannot be replaced (for example, open in Excel).
