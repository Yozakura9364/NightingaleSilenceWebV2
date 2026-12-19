"""Loopback HTTP tests using a temporary database and the production handler."""

import http.client
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from api import MAX_INGEST_BYTES, make_handler
from housing_db import HousingDB

PATH = '/api/housing/observations'
TOKEN = 'test-housing-token'
SCHEMA = 'housing.observations.v1'
NOW = 1796256000000


def batch(*observations):
    return {'schema': SCHEMA, 'observations': list(observations)}


def plot(**overrides):
    return {
        'region': 'cn', 'worldId': 123, 'districtId': 339, 'ward': 1, 'plot': 1,
        'observedAt': NOW, 'status': 'vacant', 'coverage': 'plot', **overrides,
    }


class ObservationApiTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = HousingDB(Path(temp.name) / 'housing.db')
        self.addCleanup(self.db.conn.close)
        self.run_id = self.db.start_run()
        self.address = self.start_server(TOKEN)

    def start_server(self, token):
        with patch.dict(os.environ, {'HOUSING_INGEST_TOKEN': token}):
            server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(self.db))
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_address

    def request(self, method, path, body=None, headers=None, address=None):
        connection = http.client.HTTPConnection(*(address or self.address), timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, json.loads(response.read().decode('utf-8'))
        finally:
            connection.close()

    def post(self, payload, token=TOKEN, address=None):
        headers = {'Content-Type': 'application/json'}
        if token is not None:
            headers['Authorization'] = 'Bearer ' + token
        return self.request('POST', PATH, json.dumps(payload), headers, address)

    def get(self, query='region=cn&worldId=123'):
        return self.request('GET', PATH + '?' + query)

    def test_round_trip_newest_wins_and_preserves_detail_freshness(self):
        detailed = plot(size='small', price=3750000, purchase='lottery', audience='both',
                        phase='entry', entries=0, phaseEndsAt=NOW + 100)
        sparse = plot(observedAt=NOW + 20, size=None, coverage='ward')
        self.assertEqual(self.post(batch(sparse)), (200, batch(sparse)))
        self.assertEqual(self.post(batch(detailed)), (200, batch(detailed)))
        self.assertEqual(self.get(), (200, batch({**sparse, 'size': 'small'})))

        price_scan = plot(observedAt=NOW + 30, coverage='ward', price=3700000)
        self.assertEqual(self.post(batch(price_scan))[0], 200)
        self.assertEqual(self.get(), (200, batch({**price_scan, 'size': 'small'})))
        known = json.loads(self.db.conn.execute('SELECT known_details FROM housing_observations').fetchone()[0])
        self.assertEqual(known['phase'], {'value': 'entry', 'observedAt': NOW, 'coverage': 'plot'})
        self.assertEqual(known['entries']['value'], 0)
        self.assertEqual(known['entries']['observedAt'], NOW)
        self.assertEqual(known['price']['observedAt'], NOW + 30)

        occupied = plot(observedAt=NOW + 40, status='occupied', coverage='ward')
        self.assertEqual(self.post(batch(occupied, detailed))[0], 200)
        self.assertEqual(self.get(), (200, batch(occupied)))
        future_scan = plot(observedAt=NOW + 50, coverage='ward')
        self.assertEqual(self.post(batch(future_scan))[0], 200)
        self.assertEqual(self.get(), (200, batch({**future_scan, 'size': 'small'})))

    def test_equal_time_prefers_plot_and_identical_retries_are_safe(self):
        ward = plot(status='unknown', coverage='ward')
        detail = plot(size='medium', phase=None, entries=None)
        self.assertEqual(self.post(batch(ward, detail, ward, detail))[0], 200)
        self.assertEqual(self.get(), (200, batch(detail)))

    def test_placard_details_only_exposes_fresh_public_fields(self):
        import time
        now = int(time.time())
        path = '/api/housing/placard-details?worldId=1192'
        self.assertEqual(self.request('GET', path), (200, {'version': 1, 'worldId': 1192, 'details': []}))
        self.assertEqual(self.request('GET', path + '&worldId=1192')[0], 400)
        self.assertEqual(self.request('POST', path)[0], 404)
        self.assertEqual(self.post(batch(plot(worldId=1192, observedAt=(now - 10)*1000,
            phase='entry', entries=0, phaseEndsAt=(now + 60)*1000)))[0], 200)
        code, result = self.request('GET', path)
        self.assertEqual(code, 200)
        self.assertEqual(result['worldId'], 1192)
        self.assertEqual(result['details'][0]['entries'], 0)
        self.assertEqual(set(result['details'][0]), {
            'territoryId', 'ward', 'plot', 'phase', 'audience', 'entries',
            'detailAt', 'endsAt', 'validUntil',
        })

    def test_world_discovery_and_legacy_collector_routes(self):
        cn = plot(districtId=979, ward=30, plot=60, status='unknown')
        cn_second = plot(districtId=641, ward=30, plot=60, observedAt=NOW + 5)
        cn_other = plot(worldId=122, districtId=341, status='occupied')
        global_plot = plot(region='global', districtId=340)
        self.assertEqual(self.get('region=cn'), (200, {**batch(), 'worlds': []}))
        self.assertEqual(self.post(batch(cn, global_plot, cn_second, cn_other))[0], 200)
        self.assertEqual(self.get(), (200, batch(cn_second, cn)))
        self.assertEqual(self.get('region=global&worldId=123'), (200, batch(global_plot)))
        self.assertEqual(self.get('region=global&worldId=122'), (200, batch()))
        self.assertEqual(self.get('region=cn'), (200, {**batch(), 'worlds': [
            {'region': 'cn', 'worldId': 122, 'observedAt': NOW},
            {'region': 'cn', 'worldId': 123, 'observedAt': NOW + 5},
        ]}))
        self.assertEqual(self.get('region=global'), (200, {**batch(), 'worlds': [
            {'region': 'global', 'worldId': 123, 'observedAt': NOW},
        ]}))
        self.assertEqual(self.db.conn.execute('SELECT COUNT(*) FROM current_plots').fetchone()[0], 0)
        status, health = self.request('GET', '/api/housing/health')
        self.assertEqual(status, 200)
        self.assertEqual(health['latest_run']['id'], self.run_id)
        self.assertEqual(self.request('GET', '/api/housing/current?server=1179'), (200, []))
        restarted = self.start_server(TOKEN)
        self.assertEqual(self.request('GET', PATH + '?region=cn&worldId=123', address=restarted),
                         (200, batch(cn_second, cn)))

    def test_authentication_and_disabled_ingest(self):
        disabled = self.start_server('')
        self.assertEqual(self.post(batch(plot()), address=disabled)[0], 503)
        self.assertEqual(self.post(batch(plot()), token=None)[0], 401)
        self.assertEqual(self.post(batch(plot()), token='incorrect')[0], 401)
        self.assertEqual(self.get(), (200, batch()))

    def test_invalid_requests_leave_batch_unwritten(self):
        invalid_fields = (
            {'region': 'jp'}, {'worldId': '123'}, {'districtId': 1}, {'ward': True}, {'ward': 31},
            {'plot': 0}, {'plot': 61}, {'observedAt': 1.5}, {'status': 'available'}, {'coverage': 'world'},
            {'size': 'S'}, {'audience': 'fc'}, {'purchase': 'other'}, {'phase': 'open'},
            {'price': -1}, {'entries': False}, {'phaseEndsAt': 'tomorrow'}, {'ownerName': 'example'},
        )
        for fields in invalid_fields:
            with self.subTest(fields=fields):
                status, payload = self.post(batch(plot(), plot(**fields)))
                self.assertEqual(status, 400)
                self.assertIn('observations[1]', payload['error'])
        self.assertEqual(self.post({'schema': 'other', 'observations': [plot()]})[0], 400)
        self.assertEqual(self.post(batch([plot()]))[0], 400)
        for query in ('', 'region=cn&region=global', 'region=xx', 'region=cn&worldId=',
                      'region=cn&worldId=123&worldId=123', 'region=cn&worldId=0',
                      'region=cn&worldId=9007199254740992'):
            with self.subTest(query=query):
                self.assertEqual(self.get(query)[0], 400)
        headers = {'Authorization': 'Bearer ' + TOKEN, 'Content-Type': 'application/json'}
        self.assertEqual(self.request('POST', PATH, '{', headers)[0], 400)
        self.assertEqual(self.request('POST', PATH, '{}', {**headers, 'Content-Type': 'text/plain'})[0], 415)
        oversized = {**headers, 'Content-Length': str(MAX_INGEST_BYTES + 1)}
        self.assertEqual(self.request('POST', PATH, b'', oversized)[0], 413)
        self.assertEqual(self.get(), (200, batch()))

    def test_concurrent_overlapping_batches_keep_latest(self):
        samples = [plot(observedAt=NOW + index) for index in reversed(range(12))]
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(executor.map(lambda record: self.post(batch(record)), samples))
        self.assertTrue(all(status == 200 for status, _ in responses))
        self.assertEqual(self.get(), (200, batch(samples[0])))
        with closing(sqlite3.connect(self.db.path)) as connection:
            self.assertEqual(connection.execute('SELECT COUNT(*) FROM housing_observations').fetchone()[0], 1)


if __name__ == '__main__':
    unittest.main()
