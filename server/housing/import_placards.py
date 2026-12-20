"""Import one CN placard export on the API host via its private loopback receiver."""
import argparse
import http.client
import json
import os
import sys
import time

from api import MAX_INGEST_BYTES, OBSERVATIONS_PATH, PLACARD_DETAILS_PATH
from cn_servers import SERVER_NAMES
from observations import REQUIRED, envelope, validate_envelope
from placard_details import MAX_COUNT, number, phase_window

FIELDS = REQUIRED.union(('purchase', 'phase', 'phaseEndsAt', 'entries'))


def validate_signs(raw, world, now_ms):
    if len(raw) > MAX_INGEST_BYTES or world not in SERVER_NAMES:
        raise ValueError('Invalid batch size or world')
    rows = validate_envelope(json.loads(raw))
    start, phase, end = phase_window(now_ms // 1000)
    seen = set()
    for row in rows:
        key = row['districtId'], row['ward'], row['plot']
        if (set(row) != FIELDS or key in seen or row['region'] != 'cn' or row['worldId'] != world
                or row['status'] != 'vacant' or row['coverage'] != 'plot' or row['purchase'] != 'lottery'
                or row['phase'] != phase or row['phaseEndsAt'] != end * 1000
                or not number(row['entries'], 0, MAX_COUNT)
                or not start * 1000 <= row['observedAt'] <= now_ms
                or (phase == 'results' and now_ms - row['observedAt'] >= 86400000)):
            raise ValueError('Invalid, expired or duplicate placard')
        seen.add(key)
    return rows


def transfer(rows, token, port=8790):
    """A POST echo does not prove the public read model contains an observation."""
    if not rows:
        return 0
    if not token:
        raise ValueError('Missing receiver token')
    def request(method, path, body=None, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=15)
        try:
            conn.request(method, path, body, headers or {})
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f'{method} returned HTTP {response.status}')
            return json.loads(response.read())
        finally:
            conn.close()

    batch = envelope(rows)
    reply = request('POST', OBSERVATIONS_PATH, json.dumps(batch),
                    {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token})
    if reply != batch:
        raise RuntimeError('POST acknowledgement mismatch')
    world = rows[0]['worldId']
    data = request('GET', f'{PLACARD_DETAILS_PATH}?worldId={world}')
    if data.get('version') != 1 or data.get('worldId') != world:
        raise RuntimeError('GET world mismatch')
    details = {(r['territoryId'], r['ward'], r['plot']): r for r in data['details']}
    if len(details) != len(data['details']):
        raise RuntimeError('Duplicate GET addresses')
    verified = 0
    for row in rows:
        match = details.get((row['districtId'], row['ward'], row['plot']))
        if (match and match.get('phase') == row['phase'] and match.get('endsAt') == row['phaseEndsAt']
                and number(match.get('entries'), row['entries'], MAX_COUNT)
                and (match.get('detailAt') == row['observedAt'] or match['entries'] > row['entries']
                     or match.get('detailAt', 0) > row['observedAt'])):
            verified += 1
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('world', type=int)
    parser.add_argument('--apply', action='store_true', help='submit locally then verify the read model')
    args = parser.parse_args()
    posted = False
    try:
        raw = sys.stdin.buffer.read(MAX_INGEST_BYTES + 1)
        rows = validate_signs(raw, args.world, time.time_ns() // 1000000)
        print(f'Validated {len(rows)} signs for world {args.world}')
        if args.apply and rows:
            token = os.environ.get('HOUSING_INGEST_TOKEN')
            if not token:
                parser.error('HOUSING_INGEST_TOKEN is required on the receiver host')
            posted = True
            verified = transfer(rows, token)
            print(f'Confirmed {verified}/{len(rows)} in placard-details')
            if verified != len(rows):
                return 1
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, http.client.HTTPException):
        # Never echo secrets, input fields or remote errors to the caller.
        print('Import not confirmed. Check GET before retrying.' if posted else 'Rejected input. No request sent.',
              file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
