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
from collector import LiveSales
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

    def start_server(self, token, live_sales=None):
        with patch.dict(os.environ, {'HOUSING_INGEST_TOKEN': token}):
            server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(self.db, live_sales))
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
        from placard_details import phase_window
        now = int(time.time())
        start, phase, end = phase_window(now)
        path = '/api/housing/placard-details?worldId=1192'
        self.assertEqual(self.request('GET', path), (200, {'version': 1, 'worldId': 1192, 'details': []}))
        self.assertEqual(self.request('GET', path + '&worldId=1192')[0], 400)
        self.assertEqual(self.request('POST', path)[0], 404)
        self.assertEqual(self.post(batch(plot(worldId=1192, observedAt=max(start, now - 10)*1000,
            phase=phase, entries=0, phaseEndsAt=end*1000)))[0], 200)
        code, result = self.request('GET', path)
        self.assertEqual(code, 200)
        self.assertEqual(result['worldId'], 1192)
        self.assertEqual(result['details'][0]['entries'], 0)
        self.assertEqual(set(result['details'][0]), {
            'territoryId', 'ward', 'plot', 'phase', 'audience', 'entries',
            'detailAt', 'endsAt', 'validUntil', 'price',
        })

    def test_opt_in_sales_share_one_snapshot_and_fall_back_only_on_failure(self):
        now = 1800000000
        path = '/api/housing/placard-details?worldId=1042'
        combined = path + '&includeSales=1'
        row = dict(Server=1042, Area=1, Slot=8, ID=58, Size=2, Price=0, PurchaseType=2,
                   RegionType=2, State=0, Participate=0, FirstSeen=0, LastSeen=now-1,
                   UpdateTime=0, EndTime=0, Owner='private')
        expected = dict(territoryId=340, ward=9, plot=58, purchase='lottery', lastSeenAt=(now-1)*1000)
        with patch('api.time.time', return_value=now):
            self.assertEqual(self.request('GET', combined),
                             (200, {'version':1, 'worldId':1042, 'details':[], 'sales':None}))
            self.db.store_server_snapshot(self.db.start_run(), 1042, [row])
            self.assertEqual(self.request('GET', combined)[1]['sales'], [expected])
            with patch('api.ObservationStore.list_plots', side_effect=sqlite3.OperationalError()):
                self.assertEqual(self.request('GET', combined)[1]['sales'], [expected])
                self.assertEqual(self.request('GET', path)[0], 503)
            for upstream, result in (([{**row, 'ID':12}], [{**expected, 'plot':12}]),
                                     ([], []), (TimeoutError(), [expected])):
                address = self.start_server(TOKEN, LiveSales())
                with patch('collector.get_json', side_effect=[upstream]) as fetch:
                    self.assertEqual(self.request('GET', combined + '&worldId=1042', address=address)[0], 400)
                    fetch.assert_not_called()
                    code, reply = self.request('GET', combined, address=address)
                    self.assertEqual(code, 200)
                    self.assertEqual(reply['sales'], result)
                    self.assertEqual([x['plot'] for x in reply['details']], [x['plot'] for x in result])
                    self.assertNotIn('sales', self.request('GET', path, address=address)[1])
                    fetch.assert_called_once()
            self.db.store_server_snapshot(self.db.start_run(), 1042, [])
            self.assertEqual(self.request('GET', combined)[1]['sales'], [])
        with patch('api.time.time', return_value=now + 9 * 86400):
            self.assertIsNone(self.request('GET', combined)[1]['sales'])

    def test_placard_survives_ward_only_until_vacancy_ends(self):
        from placard_details import phase_window
        now = 1800000000
        _, phase, end = phase_window(now)
        detail = plot(worldId=1042, observedAt=(now-90)*1000, phase=phase, entries=7, phaseEndsAt=end*1000)
        ward = plot(worldId=1042, observedAt=(now-60)*1000, coverage='ward')
        path = '/api/housing/placard-details?worldId=1042'
        with patch('api.time.time', return_value=now):
            self.assertEqual(self.post(batch(detail, ward))[0], 200)
            self.assertEqual(self.get('region=cn&worldId=1042'), (200, batch(ward)))
            row, = self.request('GET', path)[1]['details']
            self.assertEqual((row['entries'], row['detailAt']), (7, detail['observedAt']))
            taken = {**ward, 'status': 'occupied', 'observedAt': (now-40)*1000}
            reopened = {**ward, 'observedAt': (now-20)*1000}
            self.assertEqual(self.post(batch(reopened, taken, detail))[0], 200)
            self.assertEqual(self.request('GET', path)[1]['details'], [])

    def test_cn_entry_peak_survives_reordered_reports_until_close(self):
        from placard_details import phase_window, DAY
        start, _, end = phase_window(1800000000)
        path = '/api/housing/placard-details?worldId=1169'
        def sign(offset, count):
            return plot(worldId=1169, observedAt=start*1000+offset, phase='entry',
                        phaseEndsAt=phase_window(start + offset // 1000)[2]*1000, entries=count, purchase='lottery')
        def read(now):
            with patch('api.time.time', return_value=now):
                return self.request('GET', path)[1]['details']
        high, low = sign(1000, 13), sign(3000, 2)
        for sample in (low, high, sign(2000, 0), sign(4000, None), sign(5000, 65536)):
            self.assertEqual(self.post(batch(sample))[0], 200)
            row, = read(end-1)
            expected = low if sample is low else high
            self.assertEqual((row['entries'], row['detailAt'], row['validUntil']),
                             (expected['entries'], expected['observedAt'], end*1000))
        self.assertEqual(read(end), [])
        reset = sign(9*DAY*1000 + 1000, 0)
        self.assertEqual(self.post(batch(reset, high))[0], 200)
        self.assertEqual(read(start+9*DAY+2)[0]['entries'], 0)
        taken = {**reset, 'status': 'occupied', 'observedAt': reset['observedAt']+1000}
        new = sign(9*DAY*1000 + 3000, 1)
        self.assertEqual(self.post(batch(taken, new, {**reset, 'entries': 50}))[0], 200)
        self.assertEqual(read(start+9*DAY+4)[0]['entries'], 1)

    def test_private_import_only_accepts_current_cn_signs_and_verifies_reads(self):
        from import_placards import transfer, validate_signs
        from placard_details import phase_window
        now = 1800000000
        _, phase, end = phase_window(now)
        row = plot(worldId=1169, phase=phase, phaseEndsAt=end*1000, entries=0,
                   observedAt=(now-60)*1000, purchase='lottery')
        def read(*rows):
            return validate_signs(json.dumps(batch(*rows)).encode(), 1169, now*1000)
        self.assertEqual(read(row), [row])
        self.assertEqual(transfer(read(), None, self.address[1]), 0)
        with self.assertRaises(ValueError):
            read(row, row)
        for override in ({'worldId': 1042}, {'region':'global'}, {'coverage':'ward'},
                         {'entries': None}, {'entries': False}, {'entries': 65536},
                         {'phaseEndsAt': end*1000-1}, {'observedAt': now*1000+1},
                         {'observedAt': (now-9*86400)*1000}, {'price':3000000}, {'owner':'private'}):
            with self.assertRaises(ValueError):
                read({**row, **override})
        with patch('api.time.time', return_value=now):
            with self.assertRaisesRegex(RuntimeError, '401'):
                transfer(read(row), 'wrong', self.address[1])
            for count in (0, 0, 8, 2):
                self.assertEqual(transfer(read({**row, 'entries':count}), TOKEN, self.address[1]), 1)
            # The receiver echoes old accepted inputs after occupation. GET must disagree.
            taken = {**row, 'status':'occupied', 'observedAt':(now-30)*1000}
            self.assertEqual(self.post(batch(taken))[0],200)
            self.assertEqual(transfer(read(row), TOKEN, self.address[1]), 0)

    def test_placard_backup_replay(self):
        # Archived whitelisted values, exercised in a temporary DB at the original scan time.
        row = dict(Server=1043, Area=1, Slot=8, ID=58, Size=2, Price=47500000, PurchaseType=2,
                   RegionType=2, State=1, Participate=30, FirstSeen=1794675643,
                   LastSeen=1795445140, UpdateTime=1795409274, EndTime=1795705200)
        self.db.store_server_snapshot(self.run_id, 1043, [row])
        path = '/api/housing/placard-details?worldId=1043'
        with patch('api.time.time', return_value=1795445200):
            code, response = self.request('GET', path)
            self.assertEqual(code, 200)
            detail, = response['details']
            self.assertEqual((detail['territoryId'], detail['ward'], detail['plot']), (340, 9, 58))
            self.assertEqual((detail['audience'], detail['price'], detail['entries'], detail['endsAt']),
                             ('individual', 47500000, 30, 1795705200000))
        with patch('api.time.time', return_value=1795705200):
            self.assertEqual(self.request('GET', path)[1]['details'], [])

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
