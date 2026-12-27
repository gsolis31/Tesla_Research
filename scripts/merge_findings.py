#!/usr/bin/env python3
"""
Deterministic merge script for Tesla research findings

Takes research/findings/YYYY-MM-DD.json + data/tesla-tracking-data.json → updated data
This is the only script that writes to the main data file.

Features:
- Append-only for metrics (no overwrites)
- Caps on keyPoints/timeline (prevents unbounded growth)
- Deterministic (same inputs → same output)
- Idempotent (can re-run safely)
- Validates after merge unless --skip-validate (finalize_update.py validates once)

Usage:
    python3 scripts/merge_findings.py research/findings/2026-07-08.json
"""

import json
import sys
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional

sys.path.insert(0, str(Path(__file__).parent))
from paths import TRACKING_DATA, ROOT  # noqa: E402


# Configuration
MAX_KEY_POINTS = 15  # Cap per category
MAX_TIMELINE_EVENTS = 15  # Cap per category
MAX_WEEKLY_SUMMARIES = 52  # Keep 1 year of weekly summaries in main file


def load_json(filepath: Path) -> dict:
    """Load JSON file"""
    with open(filepath, 'r') as f:
        return json.load(f)


def save_json(data: dict, filepath: Path):
    """Save JSON file with formatting"""
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)
    print(f"✓ Saved {filepath}")


def get_monday_of_week(date_str: str) -> str:
    """Get Monday of the week for a given date (ISO week start)"""
    date = datetime.strptime(date_str, '%Y-%m-%d')
    monday = date - timedelta(days=date.weekday())
    return monday.strftime('%Y-%m-%d')


def deduplicate_key_changes(key_changes: List[dict]) -> List[dict]:
    """
    Deduplicate keyChanges by (title, category).
    When duplicates exist, keep the one with more complete data (prefers non-empty sentiment/evidence).
    """
    seen = {}
    for kc in key_changes:
        key = (kc.get('title', '').strip(), kc.get('category', '').strip())

        if key not in seen:
            seen[key] = kc
        else:
            # Keep the one with more complete data
            existing = seen[key]
            existing_score = (
                (1 if existing.get('sentiment', {}).get('rationale') else 0) +
                (1 if existing.get('evidence', {}).get('key_metrics') else 0) +
                len(existing.get('evidence', {}).get('positive_signals', [])) +
                len(existing.get('evidence', {}).get('negative_signals', []))
            )
            new_score = (
                (1 if kc.get('sentiment', {}).get('rationale') else 0) +
                (1 if kc.get('evidence', {}).get('key_metrics') else 0) +
                len(kc.get('evidence', {}).get('positive_signals', [])) +
                len(kc.get('evidence', {}).get('negative_signals', []))
            )

            if new_score > existing_score:
                seen[key] = kc

    return list(seen.values())


def merge_weekly_summary(main_data: dict, findings: dict) -> dict:
    """
    Merge keyChanges and trends into weekly summaries

    Logic:
    - If weekOf matches current week → append to existing entry
    - If new week → create new entry at beginning of array
    - Maintain reverse chronological order
    """
    week_of = findings.get('weekOf') or get_monday_of_week(findings['date'])
    key_changes = findings['findings'].get('keyChanges', [])
    trends = findings['findings'].get('trends', [])

    if not key_changes and not trends:
        print("⚠ No keyChanges or trends to merge")
        return main_data

    # Check if this week already exists
    existing_week_idx = None
    for i, week in enumerate(main_data['weeklySummaries']):
        if week['weekOf'] == week_of:
            existing_week_idx = i
            break

    if existing_week_idx is not None:
        # Append to existing week with deduplication
        print(f"✓ Appending to existing week {week_of}")
        existing_kcs = main_data['weeklySummaries'][existing_week_idx]['keyChanges']
        before_count = len(existing_kcs)

        # Combine and deduplicate
        combined = existing_kcs + key_changes
        deduplicated = deduplicate_key_changes(combined)

        main_data['weeklySummaries'][existing_week_idx]['keyChanges'] = deduplicated
        after_count = len(deduplicated)

        new_added = after_count - before_count
        total_duplicates = before_count + len(key_changes) - after_count

        if new_added > 0:
            print(f"  ✓ Added {new_added} new keyChange(s)")
        if total_duplicates > 0:
            duplicates_from_existing = before_count - len(deduplicate_key_changes(existing_kcs))
            duplicates_from_incoming = total_duplicates - duplicates_from_existing
            if duplicates_from_existing > 0:
                print(f"  ⚠ Cleaned {duplicates_from_existing} duplicate(s) from existing week")
            if duplicates_from_incoming > 0:
                print(f"  ⚠ Skipped {duplicates_from_incoming} duplicate(s) from incoming findings")
        print(f"  ✓ Week now has {after_count} keyChange(s)")

        main_data['weeklySummaries'][existing_week_idx]['trends'].extend(trends)
    else:
        # Create new week entry
        print(f"✓ Creating new week {week_of}")
        new_week = {
            'weekOf': week_of,
            'keyChanges': key_changes,
            'trends': trends
        }
        main_data['weeklySummaries'].insert(0, new_week)

    # Cap weekly summaries (keep most recent N weeks in main file)
    if len(main_data['weeklySummaries']) > MAX_WEEKLY_SUMMARIES:
        archived_count = len(main_data['weeklySummaries']) - MAX_WEEKLY_SUMMARIES
        print(f"⚠ Would archive {archived_count} old weeks (run archive script)")

    return main_data


def looks_like_registration(point: dict) -> bool:
    """True if a metric point is a DMV/registry count, not an in-service fleet print."""
    note = (point.get('note') or '').lower()
    bd = point.get('breakdown') or {}
    if isinstance(bd, dict) and bd.get('texasRegistered'):
        return True
    if 'texas-registered' in note or 'texas registered' in note:
        return True
    if 'txmccs' in note:
        return True
    if 'dmv' in note and 'registr' in note:
        return True
    if 'registration basis' in note or 'registry count' in note:
        return True
    if 'automated-vehicle registry' in note or 'automated vehicle registry' in note:
        return True
    if 'commercial registration' in note:
        return True
    return False


def merge_metrics(main_data: dict, findings: dict) -> dict:
    """
    Merge metric data points (append-only, no duplicates).

    robotaxiFleet = sum of verified city sighting floors (not a dispatch census).
    robotaxiRegistered = DMV/registry counts (never mixed into the tracked series).
    Researcher robotaxiFleet points are ignored here; the chart series is
    recomputed from robotaxiCities after city rows merge.
    """
    metrics_updates = findings['findings'].get('metrics', {})

    def get_date(point):
        return point.get('date') or point.get('lastUpdate')

    def normalize_metric_point(point: dict) -> dict:
        out = {
            'date': get_date(point),
            'count': int(
                point.get('count')
                if point.get('count') is not None
                else point.get('vehicleCount') or 0
            ),
            'note': point.get('note') or '',
        }
        if point.get('source'):
            out['source'] = point['source']
        return out

    def ensure_registered_metric():
        if 'robotaxiRegistered' not in main_data['metrics']:
            main_data['metrics']['robotaxiRegistered'] = {
                'title': 'Texas Robotaxi Registrations (DMV)',
                'region': 'Texas',
                'definition': 'DMV automated-vehicle registry counts — not active in-service fleet',
                'data': [],
            }

    def append_points(metric_name: str, points: list) -> int:
        if metric_name not in main_data['metrics']:
            if metric_name == 'robotaxiRegistered':
                ensure_registered_metric()
            else:
                print(f"⚠ Metric {metric_name} not in main data, skipping")
                return 0

        existing_dates = {
            get_date(point)
            for point in main_data['metrics'][metric_name]['data']
        }
        added = 0
        for point in points:
            point = normalize_metric_point(point)
            point_date = get_date(point)
            if point_date and point_date not in existing_dates:
                main_data['metrics'][metric_name]['data'].append(point)
                existing_dates.add(point_date)
                added += 1

        main_data['metrics'][metric_name]['data'].sort(key=lambda x: get_date(x) or '')
        return added

    for metric_name in ['cybercab', 'robotaxiFleet', 'robotaxiRegistered', 'jobPostings']:
        if metric_name not in metrics_updates:
            continue

        new_points = metrics_updates[metric_name]
        if not new_points:
            continue

        if metric_name == 'robotaxiFleet':
            # Keep the old safety net: registry dumps still move to robotaxiRegistered.
            # Do not append press-estimate or other researcher fleet points onto the
            # city sighting-floor series.
            reg_pts = [point for point in new_points if looks_like_registration(point)]
            skipped = len(new_points) - len(reg_pts)
            if skipped:
                print(f"⚠ Ignored {skipped} researcher robotaxiFleet point(s); chart uses city sighting-floor sum")
            if reg_pts:
                print(f"⚠ Re-routed {len(reg_pts)} registration point(s) → robotaxiRegistered")
                n = append_points('robotaxiRegistered', reg_pts)
                if n:
                    print(f"✓ Added {n} new robotaxiRegistered data points")
            continue

        added = append_points(metric_name, new_points)
        if added > 0:
            print(f"✓ Added {added} new {metric_name} data points")

    main_data = merge_city_fleet(main_data, findings)
    point_date = findings.get('date') or main_data.get('lastUpdated')
    main_data = upsert_city_sighting_fleet_point(main_data, point_date)
    return main_data


CITY_FLEET_BASIS = {'sighting-floor', 'company'}
CITY_STATUS = {'active', 'mapped'}
CITY_SERVICE = {'unsupervised', 'mixed', 'safety-monitor-only'}
CITY_SUM_BASIS = {'sighting-floor', 'company'}

FLEET_SERIES_TITLE = 'Tracked Robotaxi Fleet (city sighting-floor sum)'
FLEET_SERIES_TARGET = (
    'Keep the city sighting-floor sum current after every weekly update. '
    'This is not an official Tesla dispatch census.'
)
FLEET_SERIES_DEFINITION = (
    'Sum of active city rows with a verified numeric count and basis '
    'sighting-floor or company. Includes safety-monitor Bay Area. '
    'Excludes mapped-only or historical rows with no current count. '
    'Not an official Tesla dispatch census and not the Texas authorization roster.'
)


def included_city_sighting_rows(cities: list) -> list:
    """Active cities with a verified numeric sighting-floor or company count."""
    included = []
    for city in cities or []:
        count = city.get('activeVehicles')
        if city.get('status') != 'active':
            continue
        if not isinstance(count, int) or count <= 0:
            continue
        if city.get('basis') not in CITY_SUM_BASIS:
            continue
        included.append(city)
    return included


def city_sighting_floor_breakdown(cities_obj: dict) -> dict:
    """Return the inclusion-rule totals used by the tracked fleet chart."""
    rows = included_city_sighting_rows(cities_obj.get('cities') or [])
    safety = sum(
        city['activeVehicles']
        for city in rows
        if city.get('serviceType') == 'safety-monitor-only'
    )
    total = sum(city['activeVehicles'] for city in rows)
    return {
        'active': total,
        'unsupervised': total - safety,
        'safetyMonitor': safety,
        'staged': 0,
        'cities': [city.get('name') for city in rows if city.get('name')],
        'rows': rows,
    }


def upsert_city_sighting_fleet_point(main_data: dict, point_date: Optional[str]) -> dict:
    """
    Write or refresh the tracked-fleet point for this update date.

    Uses the current city table after merge so a quiet city week still
    records the latest verified sighting-floor sum.
    """
    if not point_date:
        return main_data

    cities_obj = main_data.get('metrics', {}).get('robotaxiCities') or {}
    breakdown = city_sighting_floor_breakdown(cities_obj)
    if not breakdown['rows']:
        return main_data

    fleet = main_data['metrics'].setdefault('robotaxiFleet', {})
    fleet['title'] = FLEET_SERIES_TITLE
    fleet['target'] = FLEET_SERIES_TARGET
    fleet['definition'] = FLEET_SERIES_DEFINITION
    fleet['breakdown'] = {
        'active': breakdown['active'],
        'unsupervised': breakdown['unsupervised'],
        'safetyMonitor': breakdown['safetyMonitor'],
        'staged': 0,
        'cities': breakdown['cities'],
    }

    parts = [
        f"{city['name']} {city['activeVehicles']}"
        + (
            f" (safety-monitor, as of {city.get('asOf')})"
            if city.get('serviceType') == 'safety-monitor-only'
            else (f" (as of {city.get('asOf')})" if city.get('asOf') else '')
        )
        for city in breakdown['rows']
    ]
    note = (
        f"City sighting-floor sum {breakdown['active']}: "
        f"{breakdown['unsupervised']} unsupervised/mixed + "
        f"{breakdown['safetyMonitor']} safety-monitor. "
        f"Includes Bay Area safety-monitor service. "
        f"Not an official Tesla dispatch census and not the Texas authorization roster. "
        + '; '.join(parts)
    )
    point = {
        'date': point_date,
        'count': breakdown['active'],
        'note': note,
        'source': 'https://robotaxitracker.com/',
    }

    data = fleet.setdefault('data', [])
    replaced = False
    for i, existing in enumerate(data):
        if existing.get('date') == point_date:
            data[i] = point
            replaced = True
            break
    if not replaced:
        data.append(point)
    data.sort(key=lambda item: item.get('date') or '')
    action = 'Updated' if replaced else 'Added'
    print(f"✓ {action} tracked fleet sighting-floor sum {breakdown['active']} on {point_date}")
    return main_data


def recompute_city_summary(cities_obj: dict) -> None:
    """Keep summary fields in lockstep with the city rows the dashboard reads."""
    cities = cities_obj.get('cities') or []
    summary = cities_obj.setdefault('summary', {})
    summary['totalCities'] = len(cities)
    summary['activeCities'] = sum(
        1 for c in cities
        if c.get('status') == 'active' and (c.get('activeVehicles') or 0) > 0
    )
    summary['mappedOnly'] = sum(1 for c in cities if c.get('status') == 'mapped')
    summary['unsupervisedCapable'] = sum(
        1 for c in cities if c.get('serviceType') == 'unsupervised'
    )
    summary['safetyMonitorOnly'] = sum(
        1 for c in cities if c.get('serviceType') == 'safety-monitor-only'
    )
    summary['totalActiveVehicles'] = sum(
        (c.get('activeVehicles') or 0) for c in cities if c.get('status') == 'active'
    )
    summary['definition'] = (
        'activeCities = status active AND activeVehicles > 0; '
        'totalActiveVehicles sums activeVehicles on active cities only. '
        'A row is a sighting floor or a company figure, not the Texas DMV roster.'
    )


def merge_city_fleet(main_data: dict, findings: dict) -> dict:
    """
    Upsert per-city in-service rows from findings.metrics.cityFleet.

    Accepts basis sighting-floor or company. Refuses a registry total, including
    a city count that equals a robotaxiRegistered point in the same package.
    """
    metrics_updates = findings.get('findings', {}).get('metrics', {})
    points = metrics_updates.get('cityFleet') or []
    if not points:
        return main_data

    registered_counts = set()
    for point in metrics_updates.get('robotaxiRegistered') or []:
        if point.get('count') is not None:
            registered_counts.add(int(point['count']))

    cities_obj = main_data['metrics']['robotaxiCities']
    by_name = {c.get('name'): c for c in cities_obj.get('cities', [])}
    updated_dates = []

    for point in points:
        name = point.get('name')
        basis = point.get('basis')
        count = point.get('activeVehicles')
        if count is None:
            count = point.get('count')
        if not name or count is None or basis not in CITY_FLEET_BASIS:
            print(f"⚠ Skipping city fleet point (need name, count, basis sighting-floor|company): {name}")
            continue
        count = int(count)
        if looks_like_registration(point) or count in registered_counts:
            print(f"⚠ Skipping {name}: {count} is a registry count, not a city in-service floor")
            continue

        row = by_name.get(name)
        if row is None:
            row = {
                'name': name,
                'status': 'active',
                'serviceType': 'unsupervised',
                'vehicleType': point.get('vehicleType') or 'Model Y',
                'activeVehicles': None,
                'launchDate': point.get('launchDate'),
                'serviceArea': point.get('serviceArea') or '',
                'notes': '',
            }
            cities_obj.setdefault('cities', []).append(row)
            by_name[name] = row

        status = point.get('status')
        if status in CITY_STATUS:
            row['status'] = status
        service = point.get('serviceType')
        if service in CITY_SERVICE:
            row['serviceType'] = service
        if point.get('vehicleType'):
            row['vehicleType'] = point['vehicleType']
        if point.get('serviceArea'):
            row['serviceArea'] = point['serviceArea']
        if point.get('launchDate'):
            row['launchDate'] = point['launchDate']
        row['activeVehicles'] = count
        row['asOf'] = point.get('date')
        row['basis'] = basis
        if point.get('source'):
            row['source'] = point['source']
        if point.get('notes'):
            row['notes'] = point['notes']
        if isinstance(point.get('breakdown'), dict):
            row['breakdown'] = point['breakdown']
        if row.get('asOf'):
            updated_dates.append(row['asOf'])
        print(f"✓ City fleet {name} = {count} ({basis}, {row.get('asOf')})")

    if updated_dates:
        cities_obj['lastUpdated'] = max(updated_dates)
        recompute_city_summary(cities_obj)

    return main_data


def _normalize_quarter_key(qstr: str) -> str:
    """Q2 2026 / Q2-2026 / Q2-26 → Q2-26 so we never double-count the same quarter."""
    s = str(qstr).strip().replace(' ', '-')
    parts = s.split('-')
    if len(parts) == 2 and parts[0].startswith('Q') and len(parts[1]) == 4 and parts[1].isdigit():
        return f"{parts[0]}-{parts[1][2:]}"
    return s


def _quarter_number(value) -> int:
    if value is None:
        return 0
    if isinstance(value, dict):
        return int(value.get('total') or 0)
    return int(value or 0)


def _recalculate_pd_totals(main_data: dict) -> None:
    pd = main_data['categories']['productionDelivery']
    total_production = sum(_quarter_number(q.get('production')) for q in pd['quarterlyData'])
    total_deliveries = sum(
        _quarter_number(q.get('deliveries') if q.get('deliveries') is not None else q.get('delivery'))
        for q in pd['quarterlyData']
    )
    pd['totalProduction'] = f"{total_production:,}"
    pd['totalDeliveries'] = f"{total_deliveries:,}"
    print(f"✓ Recalculated P&D totals: {total_production:,} production, {total_deliveries:,} deliveries")


def merge_quarterly_data(main_data: dict, findings: dict) -> dict:
    """
    Merge quarterly production & delivery data (append-only, no duplicates).
    Normalizes quarter labels so "Q2 2026" and "Q2-26" cannot both be stored.
    """
    new_quarters = findings['findings'].get('quarterlyData', [])
    if not new_quarters:
        return main_data

    existing = {
        _normalize_quarter_key(q['quarter']): q
        for q in main_data['categories']['productionDelivery']['quarterlyData']
    }

    added = 0
    for quarter_data in new_quarters:
        key = _normalize_quarter_key(quarter_data['quarter'])
        if key not in existing:
            entry = dict(quarter_data)
            entry['quarter'] = key
            main_data['categories']['productionDelivery']['quarterlyData'].append(entry)
            existing[key] = entry
            added += 1
        else:
            print(f"  ⚠ Skipped duplicate quarter {quarter_data.get('quarter')} (key {key})")

    if added > 0:
        print(f"✓ Added {added} new quarterly data entries")
        _recalculate_pd_totals(main_data)

    return main_data


# Researcher categoryKey → main-data key when they differ (identity for most).
# fsdv15 is a first-class category; keep this map for legacy aliases only.
CATEGORY_KEY_ALIASES = {
    'fsdV15': 'fsdv15',
    'fsd_v15': 'fsdv15',
}

# Weekly keyChange.category labels → dashboard category keys.
KEYCHANGE_CATEGORY_ALIASES = {
    'cybercab': {'Cybercab Production', 'Cybercab', 'Robotaxi'},
    'fsd': {'FSD Country Approvals', 'FSD Approvals', 'FSD'},
    'fsdv15': {'FSD v15 Software', 'FSD v14 Software'},
    'optimus': {'Optimus Production', 'Optimus'},
    'aiChip': {'AI Chip Production', 'AI Chip'},
    'battery4680': {'4680 Battery Cell Production'},
    'terafab': {'Terafab In-House Chip Manufacturing', 'Terafab Manufacturing'},
    'jobPostings': {'Job Postings'},
}

NEXT_MILESTONE_PREFIX = 'Next milestone:'


def is_next_milestone_point(point: Any) -> bool:
    """True if a keyPoint is a weekly next-milestone bullet."""
    return isinstance(point, str) and point.startswith(NEXT_MILESTONE_PREFIX)


def category_key_for_change(category_label: str) -> Optional[str]:
    """Map a keyChange category label onto a dashboard category key."""
    label = (category_label or '').strip()
    for cat_key, aliases in KEYCHANGE_CATEGORY_ALIASES.items():
        if label in aliases:
            return cat_key
    return None


def add_timeline_events(category: dict, events: List[dict]) -> int:
    """
    Append timeline events, deduped by (date, event), then cap.

    Date-only uniqueness dropped later stories that shared a calendar day.
    """
    if 'timeline' not in category:
        category['timeline'] = []

    existing = {(evt.get('date'), evt.get('event')) for evt in category['timeline']}
    added = 0
    for event in events:
        if not event:
            continue
        date = event.get('date')
        text = event.get('event')
        if not date or not text:
            continue
        key = (date, text)
        if key in existing:
            continue
        category['timeline'].append({'date': date, 'event': text})
        existing.add(key)
        added += 1

    if added:
        category['timeline'].sort(key=lambda x: x.get('date') or '')
        if len(category['timeline']) > MAX_TIMELINE_EVENTS:
            category['timeline'] = category['timeline'][-MAX_TIMELINE_EVENTS:]
    return added


def timeline_events_from_key_changes(findings: dict, cat_key: str) -> List[dict]:
    """Build timeline events from this week's verified keyChanges for one category."""
    events = []
    fallback_date = findings.get('date')
    for change in findings.get('findings', {}).get('keyChanges', []) or []:
        if category_key_for_change(change.get('category', '')) != cat_key:
            continue
        title = (change.get('title') or '').strip()
        date = change.get('date') or fallback_date
        if title and date:
            events.append({'date': date, 'event': title})
    return events


def resolve_category_key(cat_key: str, main_data: dict) -> Optional[str]:
    """Map findings category key onto a key present in main_data['categories']."""
    if cat_key in main_data['categories']:
        return cat_key
    aliased = CATEGORY_KEY_ALIASES.get(cat_key)
    if aliased and aliased in main_data['categories']:
        return aliased
    return None


def merge_category_updates(main_data: dict, findings: dict) -> dict:
    """
    Merge category updates with caps on keyPoints and timeline

    Caps prevent unbounded growth:
    - keyPoints: Keep most recent MAX_KEY_POINTS (FIFO)
    - timeline: Keep most recent MAX_TIMELINE_EVENTS (FIFO)

    Accepts both merge-schema fields (criticalNews, newKeyPoint, newTimelineEvent)
    and curator-schema fields (latestStatus, nextMilestone, concerns).

    nextMilestone replaces any prior "Next milestone:" bullet so stale weeks
    do not accumulate. A non-empty concerns list replaces the rest of
    keyPoints so last week's bullets cannot contradict this week's Latest.
    Timeline events come from newTimelineEvent when present
    and from this week's keyChanges, because later curator packages stopped
    emitting newTimelineEvent.
    """
    category_updates = findings['findings'].get('categoryUpdates', {})
    touched = set()

    for cat_key, updates in category_updates.items():
        if not updates:
            continue

        resolved = resolve_category_key(cat_key, main_data)
        if not resolved:
            print(f"⚠ Category {cat_key} not in main data, skipping")
            continue

        if resolved != cat_key:
            print(f"  → Mapped {cat_key} → {resolved}")

        category = main_data['categories'][resolved]
        touched.add(resolved)

        # criticalNews: prefer explicit field, else curator latestStatus
        critical = updates.get('criticalNews') or updates.get('latestStatus')
        if critical:
            category['criticalNews'] = critical
            print(f"✓ Updated {resolved}.criticalNews")

        # productionDelivery uses quarterlyData structure — no keyPoints/timeline
        supports_points = resolved != 'productionDelivery'

        if supports_points:
            if 'keyPoints' not in category:
                category['keyPoints'] = []

            # This week's concerns are the current keyPoints. Leaving last
            # week's bullets in place lets Latest and Key Points disagree.
            concerns = updates.get('concerns')
            if isinstance(concerns, list) and concerns:
                category['keyPoints'] = [
                    str(point).strip()
                    for point in concerns
                    if str(point).strip()
                ]
                print(f"✓ Replaced {resolved}.keyPoints from this week's concerns")

            # A new nextMilestone replaces older next-milestone bullets.
            if updates.get('nextMilestone'):
                before = len(category['keyPoints'])
                category['keyPoints'] = [
                    point for point in category['keyPoints']
                    if not is_next_milestone_point(point)
                ]
                removed_milestones = before - len(category['keyPoints'])
                if removed_milestones:
                    print(f"✓ Replaced {removed_milestones} stale next-milestone bullet(s) in {resolved}")

            # Add new keyPoint (with cap) — explicit and/or nextMilestone
            new_points = []
            if 'newKeyPoint' in updates and updates['newKeyPoint']:
                new_points.append(updates['newKeyPoint'])
            if updates.get('nextMilestone'):
                new_points.append(f"{NEXT_MILESTONE_PREFIX} {updates['nextMilestone']}")

            if new_points:
                for point in new_points:
                    if point in category['keyPoints']:
                        continue
                    category['keyPoints'].append(point)

                if len(category['keyPoints']) > MAX_KEY_POINTS:
                    removed = len(category['keyPoints']) - MAX_KEY_POINTS
                    category['keyPoints'] = category['keyPoints'][-MAX_KEY_POINTS:]
                    print(f"✓ Added keyPoint(s) to {resolved}, capped (removed {removed} old entries)")
                else:
                    print(f"✓ Added keyPoint(s) to {resolved} ({len(category['keyPoints'])}/{MAX_KEY_POINTS})")

            timeline_events = []
            if updates.get('newTimelineEvent'):
                timeline_events.append(updates['newTimelineEvent'])
            timeline_events.extend(timeline_events_from_key_changes(findings, resolved))
            added = add_timeline_events(category, timeline_events)
            if added:
                print(f"✓ Added {added} timeline event(s) to {resolved} ({len(category['timeline'])}/{MAX_TIMELINE_EVENTS})")

        # Update latestUpdate date
        category['latestUpdate'] = findings['date']

    # Categories that filed keyChanges without a categoryUpdates block still
    # need their timelines kept current.
    for cat_key in KEYCHANGE_CATEGORY_ALIASES:
        if cat_key in touched or cat_key not in main_data.get('categories', {}):
            continue
        events = timeline_events_from_key_changes(findings, cat_key)
        if not events:
            continue
        added = add_timeline_events(main_data['categories'][cat_key], events)
        if added:
            print(f"✓ Added {added} timeline event(s) to {cat_key} from keyChanges")
            main_data['categories'][cat_key]['latestUpdate'] = findings['date']

    return main_data


def apply_caps_retrospectively(main_data: dict) -> dict:
    """
    Apply caps to existing data (one-time cleanup)
    """
    print("\n[Applying caps to existing data...]")

    for cat_key, category in main_data['categories'].items():
        if cat_key == 'productionDelivery':
            continue  # Different structure

        # Cap keyPoints
        if 'keyPoints' in category and len(category['keyPoints']) > MAX_KEY_POINTS:
            before = len(category['keyPoints'])
            category['keyPoints'] = category['keyPoints'][-MAX_KEY_POINTS:]
            print(f"✓ Capped {cat_key}.keyPoints: {before} → {MAX_KEY_POINTS}")

        # Cap timeline
        if 'timeline' in category and len(category['timeline']) > MAX_TIMELINE_EVENTS:
            before = len(category['timeline'])
            # Keep most recent (timeline is chronological)
            category['timeline'] = category['timeline'][-MAX_TIMELINE_EVENTS:]
            print(f"✓ Capped {cat_key}.timeline: {before} → {MAX_TIMELINE_EVENTS}")

    return main_data


def merge_findings(
    findings_path: Path,
    data_path: Path,
    apply_caps: bool = False,
    skip_validate: bool = False,
) -> dict:
    """
    Main merge function

    Returns updated main_data
    """
    print("=" * 70)
    print("Tesla Research Findings Merge")
    print("=" * 70)

    # Load files
    print(f"\n[1/7] Loading files...")
    findings = load_json(findings_path)
    main_data = load_json(data_path)
    print(f"✓ Loaded {findings_path.name}")
    print(f"✓ Loaded {data_path.name}")

    # Update lastUpdated
    main_data['lastUpdated'] = findings['date']
    print(f"✓ Updated lastUpdated to {findings['date']}")

    # Apply retrospective caps (one-time cleanup)
    if apply_caps:
        main_data = apply_caps_retrospectively(main_data)

    # Merge weekly summary
    print(f"\n[2/7] Merging weekly summary...")
    main_data = merge_weekly_summary(main_data, findings)

    # Merge metrics
    print(f"\n[3/7] Merging metrics...")
    main_data = merge_metrics(main_data, findings)

    # Merge quarterly data
    print(f"\n[4/7] Merging quarterly data...")
    main_data = merge_quarterly_data(main_data, findings)

    # Merge category updates
    print(f"\n[5/7] Merging category updates...")
    main_data = merge_category_updates(main_data, findings)

    # Save
    print(f"\n[6/7] Saving merged data...")
    save_json(main_data, data_path)

    # Validate unless the caller (finalize_update.py) will do it once.
    if skip_validate:
        print("\n[7/7] Skipping validation (finalize runs it once)")
    else:
        print(f"\n[7/7] Validating merged data...")
        result = subprocess.run(
            ['python3', str(ROOT / 'scripts' / 'validate_data.py')],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
        )

        if result.returncode == 0:
            print("✓ Validation passed")
        else:
            print("✗ Validation failed:")
            print(result.stdout)
            sys.exit(1)

    print("\n" + "=" * 70)
    print("✓ MERGE COMPLETE")
    print("=" * 70)

    return main_data


def main():
    """CLI entry point"""
    if len(sys.argv) < 2:
        print("Usage: python3 scripts/merge_findings.py research/findings/YYYY-MM-DD.json [--apply-caps] [--skip-validate]")
        print("\nOptions:")
        print("  --apply-caps      Apply caps to existing data (one-time cleanup)")
        print("  --skip-validate   Skip validate_data.py (finalize_update.py runs it)")
        sys.exit(1)

    findings_path = Path(sys.argv[1])
    if not findings_path.is_absolute():
        findings_path = ROOT / findings_path
    apply_caps = '--apply-caps' in sys.argv
    skip_validate = '--skip-validate' in sys.argv

    if not findings_path.exists():
        print(f"Error: {findings_path} not found")
        sys.exit(1)

    merge_findings(
        findings_path,
        TRACKING_DATA,
        apply_caps=apply_caps,
        skip_validate=skip_validate,
    )


if __name__ == '__main__':
    main()
