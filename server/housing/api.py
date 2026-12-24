"""HTTP API for housing history and observations (Python stdlib only)."""

import hmac
import json
import os
import re
import socket
import sqlite3
import time
from threading import Lock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from cn_servers import CN_SERVERS, SERVER_DATACENTERS, SERVER_NAMES
from observations import ObservationStore, REGIONS, envelope, is_integer, validate_envelope

from placard_details import cached_sales, local_placards, query_details, sale_vacancies

PLACARD_DETAILS_PATH = '/api/housing/placard-details'
OBSERVATIONS_PATH = '/api/housing/observations'
MAX_INGEST_BYTES = 4 * 1024 * 1024


class IngestRequestError(ValueError):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


def make_handler(db, live_sales=None, selken_cache=None):
    observations = ObservationStore(db.path)
    local_peaks = {}
    cache_lock = Lock()
    ingest_token = os.environ.get('HOUSING_INGEST_TOKEN', '').encode('utf-8')

    class HousingApiHandler(BaseHTTPRequestHandler):
        timeout = 10  # Bound time spent waiting on an idle request socket.
        def log_message(self, *args):  # keep stdout clean
            return

        def send_json(self, payload, status=200):
            body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            if selken_cache is None or urlparse(self.path).path != PLACARD_DETAILS_PATH:
                self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):  # noqa: N802 (stdlib naming)
            # Error responses can leave the request body unread.
            self.close_connection = True
            if urlparse(self.path).path != OBSERVATIONS_PATH:
                self.send_json({'error': 'unknown route'}, status=404)
                return
            if not ingest_token:
                self.send_json({'error': 'housing ingest is disabled'}, status=503)
                return
            auth = self.headers.get_all('Authorization', [])
            parts = auth[0].split() if len(auth) == 1 else []
            if (len(parts) != 2 or parts[0].lower() != 'bearer'
                    or not hmac.compare_digest(parts[1].encode('utf-8'), ingest_token)):
                self.send_json({'error': 'invalid bearer token'}, status=401)
                return
            try:
                payload = self.read_observation_body()
            except IngestRequestError as error:
                self.send_json({'error': str(error)}, status=error.status)
                return
            except (ValueError, RecursionError):
                self.send_json({'error': 'invalid JSON observation envelope'}, status=400)
                return
            try:
                batch = validate_envelope(payload)
            except ValueError as error:
                self.send_json({'error': str(error)}, status=400)
                return
            try:
                observations.ingest(batch)
            except sqlite3.Error:
                self.send_json({'error': 'could not store housing observations'}, status=500)
                return
            self.send_json(envelope(batch))

        def read_observation_body(self):
            if self.headers.get_content_type() != 'application/json':
                raise IngestRequestError('expected application/json', 415)
            lengths = self.headers.get_all('Content-Length', [])
            if self.headers.get('Transfer-Encoding') is not None or len(lengths) != 1:
                raise IngestRequestError('expected one Content-Length and no Transfer-Encoding', 400)
            if not re.fullmatch(r'[0-9]+', lengths[0]):
                raise IngestRequestError('invalid Content-Length', 400)
            digits = lengths[0].lstrip('0')
            if len(digits) > len(str(MAX_INGEST_BYTES)) or int(digits or '0') > MAX_INGEST_BYTES:
                raise IngestRequestError('observation request is too large', 413)
            length = int(digits or '0')
            try:
                body = self.rfile.read(length)
            except socket.timeout as error:
                raise IngestRequestError('timed out reading request body', 408) from error
            if len(body) != length:
                raise IngestRequestError('incomplete request body', 400)
            return json.loads(body.decode('utf-8'))

        def do_GET(self):  # noqa: N802 (stdlib naming)
            parsed = urlparse(self.path)
            if parsed.path == OBSERVATIONS_PATH:
                self.get_observations(parse_qs(parsed.query, keep_blank_values=True))
                return
            if parsed.path == PLACARD_DETAILS_PATH:
                self.get_placard_details(parse_qs(parsed.query, keep_blank_values=True))
                return
            params = parse_qs(parsed.query)
            try:
                self.route(parsed.path, params)
            except Exception as error:  # surface as JSON, never an HTML error page
                self.send_json({'error': str(error)}, status=500)

        def get_placard_details(self, params):
            ids = params.get('worldId', [])
            if len(ids) != 1 or not re.fullmatch(r'[0-9]{1,5}', ids[0]) or int(ids[0]) not in SERVER_NAMES:
                self.send_json({'error': 'unknown worldId'}, status=400)
                return
            world_id = int(ids[0])
            try:
                sales = live_sales.get(world_id) if live_sales is not None else None
                now = int(time.time())
                payload = {'version': 1, 'worldId': world_id}
                if params.get('includeSales') == ['1']:
                    if sales is None:
                        sales = cached_sales(db.path, world_id, now)
                    payload['sales'] = sale_vacancies(sales, world_id, now)
                    sales = sales or []  # Cache already checked, even when coverage is unknown.
                try:
                    native = observations.list_plots('cn', world_id, placards=True)
                except sqlite3.Error:
                    if payload.get('sales') is None:
                        raise
                    native = []  # A placard outage must not discard an independently verified sales snapshot.
                if (selken_cache is not None and self.client_address[0] == '127.0.0.1'
                        and self.headers.get('Sec-Fetch-Site') in (None, 'same-origin', 'none')
                        and self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',
                                                         f'localhost:{self.server.server_port}')):
                    with cache_lock:
                        native.extend(local_placards(selken_cache, world_id, now, local_peaks))
                    native.sort(key=lambda row: row['observedAt'])
                payload['details'] = query_details(db.path, native, world_id, now, sales)
            except sqlite3.Error:
                self.send_json({'error': 'could not read placard details'}, status=503)
                return
            self.send_json(payload)

        def get_observations(self, params):
            regions = params.get('region', [])
            if len(regions) != 1 or regions[0] not in REGIONS:
                self.send_json({'error': 'region must be cn or global'}, status=400)
                return
            region = regions[0]
            world_ids = params.get('worldId')
            world_id = None
            if world_ids is not None:
                if len(world_ids) == 1 and re.fullmatch(r'[0-9]{1,16}', world_ids[0]):
                    world_id = int(world_ids[0])
                if not is_integer(world_id, 1):
                    self.send_json({'error': 'worldId must be a positive integer'}, status=400)
                    return
            try:
                if world_id is None:
                    payload = {**envelope([]), 'worlds': observations.list_worlds(region)}
                else:
                    payload = envelope(observations.list_plots(region, world_id))
            except sqlite3.Error:
                self.send_json({'error': 'could not read housing observations'}, status=500)
                return
            self.send_json(payload)

        def route(self, path, params):
            if path == '/api/housing/health':
                latest = db.conn.execute(
                    'SELECT id, started_at, finished_at, total_plots, failed_servers FROM poll_runs ORDER BY id DESC LIMIT 1'
                ).fetchone()
                self.send_json({'ok': True, 'latest_run': dict(latest) if latest else None})
                return
            if path == '/api/housing/servers':
                rows = db.conn.execute(
                    'SELECT s.server_id, s.plot_count, s.newest_last_seen, s.run_id, r.started_at '
                    'FROM server_snapshots s JOIN poll_runs r ON r.id = s.run_id '
                    'WHERE s.run_id = (SELECT MAX(run_id) FROM server_snapshots WHERE server_id = s.server_id)'
                ).fetchall()
                by_server = {row['server_id']: dict(row) for row in rows}
                payload = [
                    {
                        'id': server_id,
                        'name': name,
                        'datacenter': SERVER_DATACENTERS[server_id],
                        'latest': by_server.get(server_id),
                    }
                    for server_id, name, _dc in CN_SERVERS
                ]
                self.send_json(payload)
                return

            server_id = int(params.get('server', ['0'])[0])
            if server_id not in SERVER_NAMES:
                self.send_json({'error': f'unknown server id {server_id}'}, status=400)
                return
            limit = min(int(params.get('limit', ['100'])[0]), 500)
            offset = int(params.get('offset', ['0'])[0])

            if path == '/api/housing/current':
                rows = db.conn.execute(
                    'SELECT * FROM current_plots WHERE server_id = ? ORDER BY area, slot, plot_id',
                    (server_id,),
                ).fetchall()
                self.send_json([dict(row) for row in rows])
                return
            if path == '/api/housing/history':
                rows = db.conn.execute(
                    'SELECT s.run_id, s.plot_count, s.newest_last_seen, r.started_at, r.finished_at '
                    'FROM server_snapshots s JOIN poll_runs r ON r.id = s.run_id '
                    'WHERE s.server_id = ? ORDER BY s.run_id DESC LIMIT ? OFFSET ?',
                    (server_id, limit, offset),
                ).fetchall()
                self.send_json([dict(row) for row in rows])
                return
            if path == '/api/housing/events':
                rows = db.conn.execute(
                    'SELECT * FROM plot_events WHERE server_id = ? ORDER BY id DESC LIMIT ? OFFSET ?',
                    (server_id, limit, offset),
                ).fetchall()
                self.send_json([dict(row) for row in rows])
                return
            if path == '/api/housing/transfers':
                rows = db.conn.execute(
                    'SELECT * FROM transfers WHERE server_id = ? ORDER BY to_time DESC LIMIT ? OFFSET ?',
                    (server_id, limit, offset),
                ).fetchall()
                self.send_json([dict(row) for row in rows])
                return
            if path == '/api/housing/polls':
                rows = db.conn.execute(
                    'SELECT * FROM poll_runs ORDER BY id DESC LIMIT ?', (limit,)
                ).fetchall()
                self.send_json([dict(row) for row in rows])
                return
            self.send_json({'error': f'unknown route {path}'}, status=404)

    return HousingApiHandler


def serve(db, host='127.0.0.1', port=8790, live_sales=None, selken_cache=None):
    server = ThreadingHTTPServer((host, port), make_handler(db, live_sales, selken_cache))
    print(f'housing history API listening on http://{host}:{port}/api/housing/health', flush=True)
    server.serve_forever()
