# Performance · 2027-01-01

Run `r20270101T224519-a72c80`.

Partial report: Coverage scout incomplete.

## End to end

| | |
|---|---|
| Wall clock | 12m 42s |
| Accounted stage time | 12m 26s |
| Cumulative agent time | 43m 33s |
| Slowest stage | Research wave · 6m 33s |
| Slowest researcher | productionDelivery · 6m 18s |

Wall clock runs from configuration start to a successful dashboard build. It leaves out stale files, earlier runs, and other file timestamps. Cumulative agent time adds each researcher, the scout, and the curator. The nine researchers run together, so their sum is the agent time and the research wave row is the elapsed time.

## Stages

| Stage | Duration | Quality | Status | Attempts |
|---|---:|---|---|---:|
| Research configuration | 0.11s | measured | ok | 1 |
| Research wave | 6m 33s | measured | ok | 1 |
| Coverage scout | 3m 31s | measured | incomplete | 1 |
| Raw findings lint | 0.12s | measured | ok | 1 |
| Curator preparation | 0.18s | measured | ok | 1 |
| Curator execution | 5m 28s | measured | ok | 1 |
| Curated findings lint | 0.04s | measured | ok | 1 |
| Data merge | 0.28s | measured | ok | 1 |
| URL cache update | 0.92s | measured | ok | 1 |
| Archiving | 0.28s | measured | ok | 1 |
| Validation | 5.05s |  | ok | 2 |
| Dashboard build | 17.9s | measured | ok | 1 |

Research wave cumulative agent time: 34m 34s.
Time after the slowest researcher before the wave was marked done: 15.3s.
Spread from the fastest researcher to the slowest: 4m 43s.

## Researchers

| Category | Duration | Quality | Searches | URLs fetched | Filed | Status |
|---|---:|---|---:|---:|---:|---|
| cybercab | 5m 00s | estimated | 6 | 27 | 8 | ok |
| fsd | 5m 50s | estimated | 6 | 30 | 4 | ok |
| optimus | 2m 41s | estimated | 6 | 11 | 1 | ok |
| fsdv15 | 3m 57s | estimated | 6 | 12 | 3 | ok |
| productionDelivery | 6m 18s | estimated | 6 | 20 | 7 | ok |
| aiChip | 2m 47s | estimated | 6 | 12 | 0 | empty |
| battery4680 | 1m 35s | estimated | 6 | 3 | 0 | empty |
| terafab | 2m 57s | estimated | 6 | 10 | 1 | ok |
| jobPostings | 3m 30s | estimated | 6 | 11 | 1 | ok |

## Activity

- Searches: 60 (researchers 54, scout 6)
- URLs fetched: 136
- URLs discovered (search hits): 471
- Previously seen URLs among those fetches: 2. These URLs were fetched, then recognized as already seen.
- Actual cache hits: unavailable
- Skipped fetches: unavailable
- Avoided requests: unavailable
- Curator previously seen filings: 2. Filed items whose source URL was already in the URL cache.
- Findings submitted 25, accepted 25, rejected 0, duplicated 0, modified 0
- Modified counts sentiment corrections recorded by the curator.
- Validation issues: raw 0 errors / 2 warnings, curated 0 errors / 1 warnings
- Validation retries: 0
- Tokens: unavailable
- Estimated cost: unavailable

## Comparison

Baselines use complete runs whose dashboard build succeeded. Failed, incomplete, and skipped-build runs stay saved and are left out.

No earlier complete run with a successful dashboard build.


## Reruns

No stage was recorded more than once.

## Notes

- Individual researcher durations are estimates. Each one starts at the shared research start mark and ends when that category's raw findings file was written.
- The coverage scout duration ends when coverage.json was written. It is not the length of the research wave.
- Token consumption and estimated cost are unavailable because the research logs do not record them.
- Previously seen URLs were still fetched. Actual cache hits, skipped fetches, and avoided requests are unavailable because the logs do not record them.
- Search counts and finding totals come from the current research logs. A later run on this date replaces those logs.
- Wall clock runs from configuration start to a successful dashboard build. Cumulative agent time adds each researcher, the scout, and the curator. The nine researchers run together, so their sum is the agent time and the research wave row is the elapsed time.
