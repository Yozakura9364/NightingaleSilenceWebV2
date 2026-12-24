"""Project current placard observations into a narrow, public-safe read model."""
import json
from datetime import datetime
from contextlib import closing
import sqlite3

DISTRICTS = (339, 340, 341, 641, 979)
PHASES = {1: 'entry', 2: 'results', 3: 'upcoming'}
AUDIENCE = {1: 'freeCompany', 2: 'individual'}
DAY = 86400
MAX_COUNT = 65535
# Same CN phase grid as src/lib/ffxiv/time/housingCycle.ts.
ANCHOR = int(datetime.fromisoformat('2022-08-08T23:00:00+08:00').timestamp())


def cycle_start(now):
    return now - (now - ANCHOR) % (9 * DAY)


def phase_window(now):
    start = cycle_start(now)
    close = start + 5 * DAY
    return (start, 'entry', close) if now < close else (close, 'results', start + 9 * DAY)


def positive_price(value):
    return value if number(value, 1, 2**53 - 1) else None


def number(value, low, high):
    return type(value) is int and low <= value <= high


def sale_vacancies(sales, world_id, now):
    """Only a successful empty snapshot means no sales. Missing/stale data stays unknown."""
    if not sales:
        return sales
    start = cycle_start(now)
    indexed = {}
    for row in sales:
        area, slot, plot = row.get('Area'), row.get('Slot'), row.get('ID')
        purchase, last, first = row.get('PurchaseType'), row.get('LastSeen'), row.get('FirstSeen')
        if (not number(row.get('Server'), world_id, world_id) or not number(purchase, 1, 2)
                or not number(area, 0, 4) or not number(slot, 0, 29) or not number(plot, 1, 60)
                or not number(last, start, now)):
            continue
        key = area, slot, plot
        if key in indexed and indexed[key]['lastSeenAt'] >= last * 1000:
            continue
        indexed[key] = {
            'territoryId': DISTRICTS[area], 'ward': slot + 1, 'plot': plot,
            'purchase': 'lottery' if purchase == 2 else 'firstCome',
            'lastSeenAt': last * 1000,
            **({'firstSeenAt': first * 1000} if number(first, 1, last) else {}),
        }
    return [indexed[key] for key in sorted(indexed)] or None


def cached_detail(row, world_id, now):
    """Allow scan metadata, but only a current placard can supply lottery fields."""
    area, slot, plot = row.get('Area'), row.get('Slot'), row.get('ID')
    if (not number(row.get('Server'), world_id, world_id) or not number(row.get('PurchaseType'), 2, 2)
            or not number(area, 0, 4) or not number(slot, 0, 29) or not number(plot, 1, 60)):
        return None
    updated, first, ends, state = (row.get(k) for k in ('UpdateTime', 'FirstSeen', 'EndTime', 'State'))
    start, phase, boundary = phase_window(now)
    # A ward scan can supply static fields only. Never use LastSeen as a placard update.
    static = state == 0 and updated == 0 and ends == 0
    at = row.get('LastSeen') if static else updated
    if (not number(at, max(start, now - DAY + 1), now) or not number(first, 0, at)
            or not number(state, 0, 3) or not number(updated, 0, now)
            or not number(ends, 0, boundary)
            or (not static and (PHASES.get(state) != phase or ends != boundary))):
        return None
    price = positive_price(row.get('Price'))
    count, audience = row.get('Participate'), row.get('RegionType')
    audience = AUDIENCE.get(audience) if number(audience, 1, 2) else None
    if static and price is None and audience is None and not first:
        return None
    return {
        'territoryId': DISTRICTS[area], 'ward': slot + 1, 'plot': plot,
        'phase': PHASES.get(state), 'price': price, 'audience': audience,
        # Historical feed uses zero as an unset value; native explicit zero is handled below.
        'entries': count if state in (1, 2) and number(count, 1, MAX_COUNT) else None,
        **({'firstSeenAt': first * 1000} if static and first else {}),
        ('scanAt' if static else 'detailAt'): at * 1000,
        'endsAt': None if static else ends * 1000,
        'validUntil': min(boundary, at + DAY) * 1000,
    }


def entry_sample(row):
    # Only a whole, calendar-verified CN sign can establish a lower bound.
    if not row or row.get('region') != 'cn' or row.get('coverage') != 'plot' or row.get('status') != 'vacant':
        return False
    if row.get('purchase') == 'firstCome' or not number(row.get('entries'), 0, MAX_COUNT):
        return False
    _, phase, end = phase_window(row['observedAt'] // 1000)
    return phase == row.get('phase') == 'entry' and row.get('phaseEndsAt') == end * 1000


def local_placards(path, world_id, now, peaks=None):
    """Read only simultaneous CN placard observations from SelkenBox cache v2."""
    try:
        with path.open('rb') as stream:
            raw = stream.read(32 * 1024 * 1024 + 1)
        if len(raw) > 32 * 1024 * 1024:
            return []
        data = json.loads(raw)
    except (OSError, ValueError, RecursionError):
        return []
    if not isinstance(data, dict) or data.get('Version') != 2 or not isinstance(data.get('Wards'), list):
        return []
    start, phase, boundary = phase_window(now)
    samples = {}
    for group in data['Wards']:
        ward = group.get('Ward') if isinstance(group, dict) else None
        if (not isinstance(ward, dict) or ward.get('Region') != 'cn' or ward.get('WorldId') != world_id
                or ward.get('DistrictId') not in DISTRICTS or not number(ward.get('Ward'), 1, 30)
                or not isinstance(group.get('Plots'), list) or len(group['Plots']) > 60):
            continue
        for item in group['Plots']:
            if not isinstance(item, dict) or any(item.get(k) != ward[k] for k in ('Region', 'WorldId', 'DistrictId', 'Ward')):
                continue
            at, entries = item.get('EntriesObservedAt'), item.get('Entries')
            coverage, scanned = item.get('Coverage'), item.get('ObservedAt')
            if (coverage not in ('plot', 'ward') or item.get('Status') != 'vacant'
                    or item.get('Purchase') != 'lottery' or item.get('Phase') != phase
                    or not number(item.get('Plot'), 1, 60) or not number(entries, 0, MAX_COUNT)
                    or not number(at, start * 1000, now * 1000)
                    or (phase != 'entry' and at <= (now - DAY) * 1000)
                    or at != item.get('PhaseObservedAt') or not number(scanned, at, now * 1000)
                    or (coverage == 'plot' and scanned != at)):
                continue
            key = (item['DistrictId'], item['Ward'], item['Plot'])
            samples[key] = None if key in samples else {
                'region': 'cn', 'worldId': world_id, 'districtId': key[0], 'ward': key[1], 'plot': key[2],
                'coverage': 'plot', 'status': 'vacant', 'purchase': 'lottery', 'observedAt': at,
                # Phase and count were read together. The phase boundary comes from the CN calendar.
                'entries': entries, 'phase': phase, 'phaseEndsAt': boundary * 1000,
            }
    if peaks is not None:
        # Read-only mode has no ingest DB. Keep only signs still present in this world's cache.
        previous = peaks.get(world_id, {})
        for key, sample in samples.items():
            prior = previous.get(key)
            if (sample and prior and phase == 'entry' and prior['phaseEndsAt'] == boundary * 1000
                    and prior['entries'] > sample['entries'] and prior['observedAt'] <= now * 1000):
                samples[key] = prior
        peaks[world_id] = samples if phase == 'entry' else {}
    return [sample for sample in samples.values() if sample is not None]


def native_detail(row, world_id, now):
    """Only exact, vacant plot observations from Selken's own detail endpoint."""
    district, ward, plot = (row.get(k) for k in ('districtId', 'ward', 'plot'))
    phase, at, ends = (row.get(k) for k in ('phase', 'observedAt', 'phaseEndsAt'))
    start, current, boundary = phase_window(now)
    if (row.get('region') != 'cn' or row.get('worldId') != world_id
            or row.get('status') != 'vacant' or row.get('coverage') != 'plot'
            or district not in DISTRICTS or not number(ward, 1, 30) or not number(plot, 1, 60)
            or row.get('purchase') not in (None, 'lottery')
            or not number(at, start * 1000, now * 1000)):
        return None
    confirmed = entry_sample(row)
    if not confirmed and at <= (now - DAY) * 1000:
        return None
    missing_phase = phase is None and ends is None
    if phase != current or (ends is not None and ends != boundary * 1000):
        phase = ends = None
    valid = boundary * 1000
    if not confirmed:
        valid = min(valid, at + (DAY * 1000 if ends or missing_phase else 300_000))
    if valid <= now * 1000:
        return None
    count, audience = row.get('entries'), row.get('audience')
    return {
        'territoryId': district, 'ward': ward, 'plot': plot,
        **({'_missing_phase': True} if missing_phase else {}),
        'phase': phase, 'price': positive_price(row.get('price')),
        'audience': audience if audience in ('individual','freeCompany','both') else None,
        'entries': count if phase and number(count, 0, MAX_COUNT) else None,
        'detailAt': at, 'endsAt': ends, 'validUntil': valid,
    }


def preferred_details(backup, native):
    def address(value):
        return value['territoryId'], value['ward'], value['plot']
    indexed = {address(row): row for row in backup if row is not None}
    for own in (row for row in native if row is not None):
        key = address(own)
        other = indexed.get(key)
        detail = dict(own)
        missing_phase = detail.pop('_missing_phase', False)
        if other:
            if other.get('firstSeenAt') and other['firstSeenAt'] <= detail['detailAt']:
                detail['firstSeenAt'] = other['firstSeenAt']
                detail['validUntil'] = min(detail['validUntil'], other['validUntil'])
            fields = ['audience', 'price']
            if missing_phase and other['phase'] is not None:
                detail['phase'] = other['phase']
                detail['detailAt'] = other['detailAt']
            if detail['phase'] == other['phase'] and detail['phase'] is not None:
                fields.extend(('endsAt', 'entries'))
            for field in fields:
                if detail[field] is None and other[field] is not None:
                    detail[field] = other[field]
                    detail['validUntil'] = min(detail['validUntil'], other['validUntil'])
        # A shorter sales cache lifetime must not expire a confirmed native count.
        if own['phase'] == 'entry' and own['entries'] is not None and own['endsAt'] is not None:
            detail['validUntil'] = own['validUntil']
        if detail['endsAt'] is None:
            detail['phase'] = detail['entries'] = None
        indexed[key] = detail
    return [indexed[key] for key in sorted(indexed)]


def cached_sales(path, world_id, now):
    """Read one snapshot for both projections. An empty table alone proves no coverage."""
    with closing(sqlite3.connect(path)) as db:
        db.execute('BEGIN')
        rows = db.execute(
            'SELECT area,slot,plot_id,payload FROM current_plots WHERE server_id=? '
            'ORDER BY area,slot,plot_id LIMIT 9000', (world_id,),
        ).fetchall()
        if not rows:
            latest = db.execute(
                'SELECT s.plot_count,r.started_at FROM server_snapshots s JOIN poll_runs r ON r.id=s.run_id '
                'WHERE s.server_id=? ORDER BY s.run_id DESC LIMIT 1', (world_id,),
            ).fetchone()
            return [] if latest and latest[0] == 0 and cycle_start(now) <= latest[1] < now + 1 else None
    result = []
    for area, slot, plot, payload in rows:
        try:
            raw = json.loads(payload)
        except (TypeError, ValueError, RecursionError):
            continue
        if isinstance(raw, dict) and (raw.get('Area'), raw.get('Slot'), raw.get('ID')) == (area, slot, plot):
            result.append(raw)
    return result or None


def query_details(path, native_rows, world_id, now, sales=None):
    # Local read-only cache and authenticated uploads may describe the same address.
    best = {}
    for row in native_rows:
        detail = native_detail(row, world_id, now)
        if detail is None:
            continue
        key = detail['territoryId'], detail['ward'], detail['plot']
        previous = best.get(key)
        if previous and previous['phase'] == 'entry' and previous['endsAt'] and previous['entries'] is not None:
            if not entry_sample(row) or previous['entries'] > detail['entries']:
                continue
        best[key] = detail
    native = best.values()
    if sales is None:
        sales = cached_sales(path, world_id, now)
    backup = {}
    for row in sales or ():
        detail = cached_detail(row, world_id, now)
        if detail is not None:
            key = detail['territoryId'], detail['ward'], detail['plot']
            backup[key] = None if key in backup else detail
    return preferred_details(backup.values(), native)
