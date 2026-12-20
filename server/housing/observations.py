"""Validate and store v1 housing observations independently of collector data."""

import json
import sqlite3
from contextlib import closing

from placard_details import entry_sample

SCHEMA_NAME = 'housing.observations.v1'
MAX_OBSERVATIONS = 9000  # Five districts with thirty wards of sixty plots each.
MAX_INTEGER = 2**53 - 1  # Exact in both Python and JavaScript.
REGIONS = ('cn', 'global')
DISTRICT_IDS = (339, 340, 341, 641, 979)
PLOT_KEY = ('region', 'worldId', 'districtId', 'ward', 'plot')
REQUIRED = frozenset((*PLOT_KEY, 'observedAt', 'status', 'coverage'))
OPTIONAL_CHOICES = {
    'size': ('small', 'medium', 'large'),
    'audience': ('individual', 'freeCompany', 'both'),
    'purchase': ('lottery', 'firstCome'),
    'phase': ('entry', 'results', 'upcoming'),
}
OPTIONAL_NUMBERS = ('price', 'entries', 'phaseEndsAt')
OPTIONAL = (*OPTIONAL_CHOICES, *OPTIONAL_NUMBERS)
ALLOWED = REQUIRED.union(OPTIONAL)

TABLE_SQL = '''
CREATE TABLE IF NOT EXISTS housing_observations (
    region TEXT NOT NULL,
    world_id INTEGER NOT NULL,
    district_id INTEGER NOT NULL,
    ward INTEGER NOT NULL,
    plot INTEGER NOT NULL,
    observed_at INTEGER NOT NULL,
    latest_payload TEXT NOT NULL,
    known_details TEXT NOT NULL,
    PRIMARY KEY (region, world_id, district_id, ward, plot)
) WITHOUT ROWID
'''

SELECT_PLOT = '''
SELECT latest_payload, known_details FROM housing_observations
WHERE region = ? AND world_id = ? AND district_id = ? AND ward = ? AND plot = ?
'''

UPSERT_PLOT = '''
INSERT INTO housing_observations (
    region, world_id, district_id, ward, plot, observed_at, latest_payload, known_details
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (region, world_id, district_id, ward, plot) DO UPDATE SET
    observed_at = excluded.observed_at,
    latest_payload = excluded.latest_payload,
    known_details = excluded.known_details
'''


def envelope(observations):
    return {'schema': SCHEMA_NAME, 'observations': observations}


def is_integer(value, minimum=0, maximum=MAX_INTEGER):
    return type(value) is int and minimum <= value <= maximum


def validate_envelope(payload):
    if not isinstance(payload, dict) or set(payload) != {'schema', 'observations'}:
        raise ValueError('expected a housing observation envelope')
    if payload['schema'] != SCHEMA_NAME:
        raise ValueError('unsupported observation schema')
    observations = payload['observations']
    if not isinstance(observations, list) or len(observations) > MAX_OBSERVATIONS:
        raise ValueError(f'observations must be an array of at most {MAX_OBSERVATIONS} records')
    for index, observation in enumerate(observations):
        try:
            validate_observation(observation)
        except ValueError as error:
            raise ValueError(f'observations[{index}]: {error}') from error
    return observations


def validate_observation(observation):
    if not isinstance(observation, dict) or not REQUIRED <= observation.keys():
        raise ValueError('missing required observation fields')
    if observation.keys() - ALLOWED:
        raise ValueError('unsupported observation fields')
    if observation['region'] not in REGIONS:
        raise ValueError('invalid region')
    if not is_integer(observation['worldId'], 1):
        raise ValueError('invalid worldId')
    district = observation['districtId']
    if type(district) is not int or district not in DISTRICT_IDS:
        raise ValueError('invalid districtId')
    for field, minimum, maximum in (('ward', 1, 30), ('plot', 1, 60), ('observedAt', 0, MAX_INTEGER)):
        if not is_integer(observation[field], minimum, maximum):
            raise ValueError(f'invalid {field}')
    if observation['status'] not in ('vacant', 'occupied', 'unknown'):
        raise ValueError('invalid status')
    if observation['coverage'] not in ('plot', 'ward'):
        raise ValueError('invalid coverage')
    for field, options in OPTIONAL_CHOICES.items():
        value = observation.get(field)
        if value is not None and value not in options:
            raise ValueError(f'invalid {field}')
    for field in OPTIONAL_NUMBERS:
        value = observation.get(field)
        if value is not None and not is_integer(value):
            raise ValueError(f'invalid {field}')


def fresher(observation, previous):
    if previous is None:
        return True
    return (observation['observedAt'], observation['coverage'] == 'plot') > (
        previous['observedAt'], previous['coverage'] == 'plot',
    )


class ObservationStore:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(TABLE_SQL)

    def ingest(self, observations):
        if not observations:
            return
        with closing(sqlite3.connect(self.path)) as conn, conn:
            # Lock before reading the existing rows so concurrent batches cannot
            # compare against the same old value and overwrite a newer sample.
            conn.execute('BEGIN IMMEDIATE')
            for observation in observations:
                key = tuple(observation[field] for field in PLOT_KEY)
                row = conn.execute(SELECT_PLOT, key).fetchone()
                latest_payload, known_payload = row or (None, '{}')
                latest = json.loads(latest_payload) if latest_payload is not None else None
                known = json.loads(known_payload)
                # Keep one whole CN placard sample, never combine a count with
                # another scan's deadline. Non-vacancy is a barrier for late retries.
                if observation['region'] == 'cn':
                    prior = known.get('_placard')
                    peak = known.get('_entry_peak')
                    barrier = known.get('_entry_barrier', -1)
                    for item in (prior, latest, observation):
                        if not item:
                            continue
                        if item['status'] != 'vacant' or item.get('purchase') == 'firstCome':
                            barrier = max(barrier, item['observedAt'])
                            if peak and peak['observedAt'] <= barrier:
                                peak = None
                        elif item['observedAt'] > barrier and entry_sample(item):
                            if not peak or (item['phaseEndsAt'], item['entries'], item['observedAt']) > (
                                    peak['phaseEndsAt'], peak['entries'], peak['observedAt']):
                                peak = item
                        if (item['coverage'] == 'plot' or item['status'] != 'vacant'
                                     or item.get('purchase') == 'firstCome') and fresher(item, prior):
                            prior = item
                    if prior:
                        known['_placard'] = prior
                    if barrier >= 0:
                        known['_entry_barrier'] = barrier
                    if peak:
                        known['_entry_peak'] = peak
                    else:
                        known.pop('_entry_peak', None)
                if fresher(observation, latest):
                    latest = observation
                    latest_payload = json.dumps(observation, separators=(',', ':'))
                # Market details stay separate with field-level timestamps. They
                # may describe an older listing and must never fill a GET row.
                fields = OPTIONAL if observation['status'] == 'vacant' else ('size',)
                for field in fields:
                    value = observation.get(field)
                    if value is not None and fresher(observation, known.get(field)):
                        known[field] = {
                            'value': value,
                            'observedAt': observation['observedAt'],
                            'coverage': observation['coverage'],
                        }
                known_payload = json.dumps(known, separators=(',', ':'))
                if row != (latest_payload, known_payload):
                    conn.execute(UPSERT_PLOT, (*key, latest['observedAt'], latest_payload, known_payload))

    def list_worlds(self, region):
        with closing(sqlite3.connect(self.path)) as conn:
            rows = conn.execute('''
                SELECT world_id, MAX(observed_at) FROM housing_observations
                WHERE region = ? GROUP BY world_id ORDER BY world_id
            ''', (region,)).fetchall()
        return [
            {'region': region, 'worldId': world_id, 'observedAt': observed_at}
            for world_id, observed_at in rows
        ]

    def list_plots(self, region, world_id, *, placards=False):
        with closing(sqlite3.connect(self.path)) as conn:
            rows = conn.execute('''
                SELECT latest_payload, known_details FROM housing_observations
                WHERE region = ? AND world_id = ? ORDER BY district_id, ward, plot
            ''', (region, world_id)).fetchall()
        observations = []
        for payload, known_payload in rows:
            observation = json.loads(payload)
            if placards and region == 'cn':
                if observation['status'] != 'vacant' or observation.get('purchase') == 'firstCome':
                    continue
                known = json.loads(known_payload)
                prior = known.get('_placard', observation)
                peak = known.get('_entry_peak')
                if peak and peak['phaseEndsAt'] > prior['observedAt']:
                    prior = peak
                if (prior['coverage'] == 'plot' and prior['status'] == 'vacant'
                        and known.get('_entry_barrier', -1) < prior['observedAt'] <= observation['observedAt']):
                    observations.append(prior)
                continue
            if (observation['status'] == 'vacant' and observation['coverage'] == 'ward'
                    and observation.get('size') is None):
                known_size = json.loads(known_payload).get('size')
                if known_size is not None:
                    observation['size'] = known_size['value']
            observations.append(observation)
        return observations
