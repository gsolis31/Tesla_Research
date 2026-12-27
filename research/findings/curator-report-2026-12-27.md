# Curator report — 2026-12-27

Edited the assembled draft in place. Did not rebuild from raw findings.

## Remaining keyChanges

17

## mustFix

`review.mustFix` was empty. Every remaining keyChange already has `status` equal to `sentiment.reality`. No titles exceeded 120 characters. No missing rationale where headline and reality differ. `sentimentCorrected`: 0.

## cacheHits

1. **LinkedIn postings at 7,261, down 84 from 7,345** (`https://altindex.com/ticker/tsla/job-posts`) — **kept**. Last week filed 7,345 on 19 December from the same URL. This week the count moved to 7,261 on the 27 December fetch. That is a new weekly print, not a recap of the prior filing. `priorReality` was negative; this week's reality stays negative.

2. **Robot-training listings at 177, down from 183 on 20 Dec** (`https://robottraining.jobs/research/tesla-optimus-hiring-data`) — **kept**. Cached title was a four-week net +5 / not-a-ramp filing. This week the tracker count fell from 183 on 20 December to 177 on 25 December. New count, new development.

`duplicatesRemoved`: 0.

## realityChanges

- **Robot-training listings at 177, down from 183 on 20 Dec**: `priorReality` neutral, this week `reality` negative. **Kept the new reality.** The description names a moved count (183 → 177) plus 52 new listings versus 71 removals over 28 November–25 December. Status remains negative, matching reality.

## coverageGaps

All seven URLs were fetched.

1. **Switzerland approves Tesla Assisted Driving and rollout starts** — `rejected-recap`. Draft already files the 21 December ASTRA approval, CHF 99/month, and staged Swiss activation.
2. **Tesla app 4.64.0 adds personal Cybercab support and a Banish-style drop-off flow** — `filed` under Cybercab Production. In-window 19 December app support and drop-off teardown; Tesla has not said when owners get the controls.
3. **Tesla says Texas construction began on an Optimus factory, $8B chip fab, and $10.1B solar fab** — `filed` under Terafab In-House Chip Manufacturing. Company confirmation of a 2026 construction start on the Giga Texas research fab; last week had the $8 billion figure and grant, not this construction-start claim.
4. **Fort Bend Crystal Sun solar factory moves from site prep to foundation caissons** — `rejected-weak`. Solar-cell factory work is outside the nine tracked categories; `likelyCategory` was unknown.
5. **Tesla Semi 2026.44.25.9 adds fleet preconditioning; Indiana's first Megacharger opens** — `filed` under Vehicle Production & Delivery. New versus last week's Bloomington 18-stall expansion; Semi volume still unpublished.
6. **Giga Berlin expects thousands more hires as it prepares Cybercab production; Model Y leads Europe in November** — `rejected-weak`. Newsletter recap of already-filed stories; Berlin four-digit hire claim is a 2029 expectation without current posting counts.
7. **Tesla launches Powershare V2L in France, limited to late-2026 Model 3 and Model Y** — `rejected-weak`. Hardware-limited owner feature; does not change production, deliveries, or a tracked regulatory milestone.

## metricDrops

`review.metricDrops` was empty. Registry count 2,862 stays on `robotaxiRegistered`. `robotaxiFleet` and city rows were left empty. No drop was remapped.

## Sentiment flips, weak claims, trends, quiet categories

- Sentiment flips: 0. No `status`/`reality` mismatch in the draft.
- Weak claims removed: 0. The unconfirmed P Equity Optimus summary is NextBigFuture, not Electrek-only, and is already filed as negative/unconfirmed. Job-posting tracker counts are specific weekly prints.
- Trends replaced. Assembled placeholders led with Round Rock, v15.1.6 install share, Switzerland, and the unconfirmed Optimus claim. Replaced with the week's points: first private Cybercab delivery; Germany and Switzerland TAD approvals with EU-wide validity still pending; v15.2 Early Access and v15.1.6 still short of wide release; EMAG clearance without a closed deal or disclosed Optimus output. Four trends kept.
- Empty assembled categories: `aiChip` and `battery4680` filed no keyChanges this week. `terafab` was empty in the draft and now has the company construction-start filing from the coverage gap. Raw search logs were not reopened.

## Output

- `/agent/repos/Tesla_Research/research/findings/2026-12-27.json`
- `research/findings/curator-report-2026-12-27.md`
