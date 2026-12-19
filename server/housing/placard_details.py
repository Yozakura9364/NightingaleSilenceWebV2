"""Project current placard observations into a narrow, public-safe read model."""
import json
from contextlib import closing
import sqlite3

DISTRICTS = (339, 340, 341, 641, 979)
PHASES = {1: 'entry', 2: 'results', 3: 'upcoming'}
AUDIENCE = {1: 'freeCompany', 2: 'individual'}
DAY = 86400
MAX_COUNT = 65535


def number(value, low, high):
    return type(value) is int and low <= value <= high


def cached_detail(row, world_id, now):
    """Only actual placard details. LastSeen is a ward scan, not a placard timestamp."""
    area, slot, plot = row.get('Area'), row.get('Slot'), row.get('ID')
    if (row.get('Server') != world_id or row.get('PurchaseType') != 2
            or not number(area, 0, 4) or not number(slot, 0, 29) or not number(plot, 1, 60)):
        return None
    updated, first, ends, state = (row.get(k) for k in ('UpdateTime', 'FirstSeen', 'EndTime', 'State'))
    if (not number(updated, now - DAY, now + 120) or
            not number(first, 0, updated) or
            not number(ends, max(now, updated) + 1, now + 14 * DAY) or
            not number(state, 1, 3)):
        return None
    count, audience = row.get('Participate'), row.get('RegionType')
    return {
        'territoryId': DISTRICTS[area], 'ward': slot + 1, 'plot': plot,
        'phase': PHASES[state], 'audience': AUDIENCE.get(audience) if number(audience, 1, 2) else None,
        # Historical feed uses zero as an unset value; native explicit zero is handled below.
        'entries': count if state in (1, 2) and number(count, 1, MAX_COUNT) else None,
        'detailAt': updated * 1000, 'endsAt': ends * 1000, 'validUntil': min(ends, updated + DAY) * 1000,
    }


def native_detail(row, world_id, now):
    """Only exact, vacant plot observations from Selken's own detail endpoint."""
    district, ward, plot = (row.get(k) for k in ('districtId', 'ward', 'plot'))
    phase, at, ends = (row.get(k) for k in ('phase', 'observedAt', 'phaseEndsAt'))
    if (row.get('region') != 'cn' or row.get('worldId') != world_id
            or row.get('status') != 'vacant' or row.get('coverage') != 'plot'
            or district not in DISTRICTS or not number(ward, 1, 30) or not number(plot, 1, 60)
            or phase not in PHASES.values() or not number(at, (now - DAY) * 1000, (now + 120) * 1000)):
        return None
    if ends is not None and not number(ends, max(now * 1000, at) + 1, (now + 14 * DAY) * 1000):
        return None
    valid = min(ends, at + DAY * 1000) if ends is not None else at + 300_000
    if valid <= now * 1000:
        return None
    count, audience = row.get('entries'), row.get('audience')
    return {
        'territoryId': district, 'ward': ward, 'plot': plot,
        'phase': phase, 'audience': audience if audience in ('individual','freeCompany','both') else None,
        'entries': count if phase != 'upcoming' and number(count, 0, MAX_COUNT) else None,
        'detailAt': at, 'endsAt': ends, 'validUntil': valid,
    }


def preferred_details(backup, native):
    def address(value):
        return value['territoryId'], value['ward'], value['plot']
    indexed = {address(row): row for row in backup if row is not None}
    for own in (row for row in native if row is not None):
        key = address(own)
        other = indexed.get(key)
        if (other and own['phase'] == other['phase'] and other['endsAt'] > own['detailAt']
                and (own['endsAt'] is None or own['endsAt'] == other['endsAt'])):
            detail = dict(own)
            for field in ('audience', 'endsAt', 'entries'):
                # Never replace an explicit zero or a newer known field.
                if detail[field] is None and other[field] is not None:
                    detail[field] = other[field]
                    detail['validUntil'] = min(detail['validUntil'], other['validUntil'])
            indexed[key] = detail
        else:
            indexed[key] = own
    return [indexed[key] for key in sorted(indexed)]


def query_details(path, native_rows, world_id, now):
    with closing(sqlite3.connect(path)) as db:
        rows = db.execute(
            'SELECT payload FROM current_plots WHERE server_id=? AND purchase_type=2 '
            'AND state IN (1,2,3) AND end_time>? ORDER BY area,slot,plot_id LIMIT 9000',
            (world_id, now),
        ).fetchall()
    backup = []
    for (payload,) in rows:
        try:
            raw = json.loads(payload)
        except (TypeError, ValueError):
            continue
        if isinstance(raw, dict):
            backup.append(cached_detail(raw, world_id, now))
    return preferred_details(backup, (native_detail(row, world_id, now) for row in native_rows))
