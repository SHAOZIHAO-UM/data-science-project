#!/usr/bin/env python3
"""Reconcile Team 02's released aggregates and regenerate portfolio figures."""
from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import html
import json
import math
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = 'https://github.com/lizhi19930671951-code/cisc7204-Class_D-Team_02-Repository'
CONTRASTS = (
    ('temp_50_to_60', '50 to 60 °F'), ('temp_70_to_80', '70 to 80 °F'),
    ('measurable_vs_zero', 'Measurable vs. recorded zero'), ('trace_vs_zero', 'Trace vs. recorded zero'),
)
PARTS = ('estimate', 'lower', 'upper')


def need(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def reconcile(team: Path) -> dict:
    paths = {name: team / 'results' / name for name in (
        'audit.json', 'trip_inventory.csv', 'daily_2023.csv', 'model_summary.json',
        'temperature_contrasts.csv', 'coefficients.csv',
    )}
    audit = read_json(paths['audit.json'])
    inventory = rows(paths['trip_inventory.csv'])
    daily = rows(paths['daily_2023.csv'])
    summary = read_json(paths['model_summary.json'])
    temperatures = rows(paths['temperature_contrasts.csv'])
    coeffs = rows(paths['coefficients.csv'])

    need(len(inventory) == audit['shards'] == 40 and len({r['file'] for r in inventory}) == 40,
         'Inventory must contain 40 distinct shards.')
    for field in ('raw', 'valid_before_dedup', 'invalid_id', 'invalid_timestamp',
                  'nonpositive_naive_duration', 'out_of_year',
                  'start_month_differs_from_archive', 'missing_coordinates'):
        need(sum(int(r[field]) for r in inventory) == audit[field], f'Inventory total differs from audit: {field}.')
    need(audit['invalid_id'] == audit['invalid_timestamp'] == 0, 'The pinned release has no invalid IDs or timestamps.')
    need(audit['duplicate_valid'] == 0, 'The pinned audit should report zero valid-ID duplicates.')
    exclusions = audit['nonpositive_naive_duration'] + audit['out_of_year']
    need(audit['raw'] - exclusions == audit['valid_before_dedup'], 'Raw/exclusion balance does not close.')
    need(audit['valid_before_dedup'] - audit['duplicate_valid'] == audit['retained'], 'Retained total does not reconcile.')

    dates = [date.fromisoformat(r['date']) for r in daily]
    expected = {date(2023, 1, 1) + timedelta(days=i) for i in range(365)}
    need(len(dates) == len(set(dates)) == audit['joined_days'] == 365 and set(dates) == expected,
         'The daily table must contain exactly one row per 2023 calendar date.')
    need({r['station'] for r in daily} == {'USW00094728'}, 'Unexpected weather station in joined table.')
    monthly = Counter()
    for d, r in zip(dates, daily):
        starts = int(r['ride_count'])
        parts = [int(r[k]) for k in ('casual_count', 'member_count', 'other_rider_count')]
        need(starts > 0 and min(parts) >= 0 and starts == sum(parts), f'Rider counts do not reconcile on {d}.')
        need(d.month == int(r['month']) and d.weekday() == int(r['weekday']), f'Calendar fields differ on {d}.')
        monthly[d.month] += starts
    need(sum(monthly.values()) == audit['retained'], 'Daily starts do not sum to the retained total.')
    need(summary['n'] == summary['models']['calendar']['n'] == summary['models']['adjusted']['n'] == len(dates),
         'Reported model sample sizes differ from the daily table.')

    def single(records: list[dict], **keys: str) -> dict:
        matches = [r for r in records if all(r[k] == v for k, v in keys.items())]
        need(len(matches) == 1, f'Expected a single source row for {keys}.')
        return matches[0]

    independent = {
        'temp_50_to_60': single(temperatures, from_f='50', to_f='60'),
        'temp_70_to_80': single(temperatures, from_f='70', to_f='80'),
        'measurable_vs_zero': single(coeffs, model='adjusted', term='measurable'),
        'trace_vs_zero': single(coeffs, model='adjusted', term='trace'),
    }
    results = []
    for key, label in CONTRASTS:
        values = {k: float(summary[key][k]) for k in PARTS}
        need(all(math.isclose(v, float(independent[key][k]), rel_tol=0, abs_tol=1e-8) for k, v in values.items()),
             f'Contrast or interval differs across released artifacts: {key}.')
        need(values['lower'] < values['estimate'] < values['upper'], f'Invalid interval: {key}.')
        results.append({'key': key, 'label': label, **values})

    return {
        'source_repository': SOURCE,
        'source_sha256': {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in paths.items()},
        'audit': {'shards': audit['shards'], 'raw_rows': audit['raw'],
                  'nonpositive_durations': audit['nonpositive_naive_duration'],
                  'outside_2023': audit['out_of_year'], 'retained_starts': audit['retained'],
                  'joined_dates': len(dates), 'reported_duplicate_valid_ids': audit['duplicate_valid'],
                  'missing_coordinates': audit['missing_coordinates'],
                  'archive_month_mismatches': audit['start_month_differs_from_archive']},
        'monthly_starts': [{'month': k, 'starts': monthly[k]} for k in range(1, 13)],
        'model_fit': {'days': summary['n'], 'calendar_r2': summary['models']['calendar']['r2'],
                      'adjusted_r2': summary['models']['adjusted']['r2']},
        'contrasts': results,
    }


def label(x: float, y: float, content: str, cls: str = '', anchor: str = 'start') -> str:
    return f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" class="{cls}">{html.escape(content)}</text>'


def line(x1: float, y1: float, x2: float, y2: float, style: str = 'grid') -> str:
    return f'<line x1="{x1:.2f}" x2="{x2:.2f}" y1="{y1:.2f}" y2="{y2:.2f}" class="{style}"/>'


def svg(title: str, desc: str, marks: list[str], h: int = 340) -> str:
    return '\n'.join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {h}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{html.escape(title)}</title><desc id="desc">{html.escape(desc)}</desc>',
        '<style>text{font:15px system-ui,sans-serif;fill:#3c5060}.title{font-size:25px;font-weight:700;fill:#142b37}'
        '.unit{font-size:14px}.grid{stroke:#dbe3e6}.strong{stroke:#49616d;stroke-width:1.3}'
        '.bar{fill:#178074}.peak{fill:#0e5c54}.pos{stroke:#146c62;stroke-width:3}.neg{stroke:#a44832;stroke-width:3}'
        '.trace{stroke:#596c7d;stroke-width:3}.posdot{fill:#146c62}.negdot{fill:#a44832}.tracedot{fill:#596c7d}</style>',
        f'<rect width="640" height="{h}" fill="#fff"/>', *marks, '</svg>\n',
    ])


def monthly_svg(report: dict) -> str:
    series = report['monthly_starts']
    maximum = max(r['starts'] for r in series)
    y0, top = 280, 70
    ceiling = math.ceil(maximum / 1_000_000) * 1_000_000
    marks = [label(30, 36, 'Recorded starts by month', 'title'), label(30, 58, 'Trip starts (millions)', 'unit')]
    for value in range(0, ceiling + 1, 1_000_000):
        y = y0 - (y0 - top) * value / ceiling
        marks.extend([line(62, y, 610, y, 'strong' if value == 0 else 'grid'),
                      label(53, y + 5, f'{value // 1_000_000}', anchor='end')])
    for i, r in enumerate(series):
        x = 71 + i * 45
        height = (y0 - top) * r['starts'] / ceiling
        month = calendar.month_abbr[r['month']]
        style = 'peak' if r['starts'] == maximum else 'bar'
        marks.append(f'<rect x="{x}" y="{y0-height:.2f}" width="31" height="{height:.2f}" rx="3" class="{style}"><title>{month}: {r["starts"]:,} starts</title></rect>')
        marks.append(label(x + 15.5, 303, month, anchor='middle'))
    marks.append(label(337, 328, 'Calendar month, 2023', 'unit', 'middle'))
    desc = '; '.join(f'{calendar.month_name[r["month"]]}: {r["starts"]:,}' for r in series)
    return svg('Recorded Citi Bike starts by month in 2023', desc, marks)


def contrasts_svg(report: dict) -> str:
    scale = lambda value: 250 + (value + 30_000) / 50_000 * 348
    marks = [label(30, 38, 'Adjusted weather contrasts', 'title'),
             label(30, 61, 'Team model estimates and pointwise 95% HAC intervals', 'unit')]
    for tick in (-30_000, -20_000, -10_000, 0, 10_000, 20_000):
        x = scale(tick)
        marks.extend([line(x, 82, x, 262, 'strong' if tick == 0 else 'grid'),
                      label(x, 285, f'{tick // 1000}k' if tick else '0', anchor='middle')])
    for i, r in enumerate(report['contrasts']):
        y = 105 + i * 44
        a, b, v = (scale(r[k]) for k in ('lower', 'upper', 'estimate'))
        cls = 'trace' if r['lower'] <= 0 <= r['upper'] else 'neg' if r['estimate'] < 0 else 'pos'
        marks.extend([label(30, y + 5, r['label']), line(a, y, b, y, cls), line(a, y - 6, a, y + 6, cls),
                      line(b, y - 6, b, y + 6, cls), f'<circle cx="{v:.2f}" cy="{y}" r="6" class="{cls}dot"/>'])
    marks.append(label(425, 318, 'Difference in recorded starts per day', 'unit', 'middle'))
    desc = '; '.join(f'{r["label"]}: {r["estimate"]:,.0f}, interval {r["lower"]:,.0f} to {r["upper"]:,.0f}'
                     for r in report['contrasts'])
    return svg('Adjusted weather contrasts', desc, marks)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--team-dir', type=Path, help='Team 02 clone or extracted repository root')
    parser.add_argument('--write-release', action='store_true', help='Write a new release snapshot after verification')
    args = parser.parse_args()
    if args.write_release and not args.team_dir:
        parser.error('--write-release requires --team-dir')
    release = ROOT / 'data' / 'release.json'
    try:
        if args.team_dir:
            report = reconcile(args.team_dir)
            if args.write_release:
                release.parent.mkdir(exist_ok=True)
                release.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            else:
                existing = read_json(release)
                changed = [k for k, v in report['source_sha256'].items() if existing['source_sha256'].get(k) != v]
                need(not changed, f'Source bytes differ from the pinned snapshot: {", ".join(changed)}.')
                need(report == existing, 'Computed values differ from the pinned release snapshot.')
            print('PASS: inventory, row balance, date coverage, rider totals, and released model contrasts.')
        else:
            report = read_json(release)
            print('Using the packaged aggregate snapshot; upstream files were not rechecked.')
        figures = ROOT / 'figures'
        figures.mkdir(exist_ok=True)
        for filename, rendered in (('monthly-starts.svg', monthly_svg(report)), ('weather-contrasts.svg', contrasts_svg(report))):
            (figures / filename).write_text(rendered, encoding='utf-8')
        print('Wrote figures/monthly-starts.svg and figures/weather-contrasts.svg.')
    except (OSError, KeyError, ValueError) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == '__main__':
    main()
