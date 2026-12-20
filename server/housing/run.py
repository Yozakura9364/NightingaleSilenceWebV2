"""Run the housing API and optionally the CN housing history collector.

usage:
    python server/housing/run.py            # collector thread + API on 127.0.0.1:8790
    python server/housing/run.py --once     # collect one round and exit
    python server/housing/run.py --api-only # serve the API without polling upstream
"""

import argparse
import threading
from pathlib import Path

from api import serve
from collector import LiveSales, collect_once
from housing_db import HousingDB


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default=str(Path(__file__).parent / 'data' / 'housing.db'))
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8790)
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--api-only', action='store_true')
    parser.add_argument('--live-details', action='store_true',
                        help='fetch sales for the requested world only, on the loopback API')
    parser.add_argument('--selken-cache', type=Path, help='read local CN SelkenBox housing cache v2')
    args = parser.parse_args()
    if args.selken_cache and (not args.api_only or args.once or args.host != '127.0.0.1'
                              or args.selken_cache.name != 'housing-scan-cache.json'):
        parser.error('--selken-cache requires a local housing-scan-cache.json and loopback --api-only')
    if args.live_details and (not args.api_only or args.once or args.host != '127.0.0.1'):
        parser.error('--live-details requires --api-only on 127.0.0.1, without --once')

    db = HousingDB(args.db)
    if args.once:
        collect_once(db)
        return
    if not args.api_only:
        def loop():
            import time
            from collector import POLL_INTERVAL
            while True:
                started = time.time()
                try:
                    collect_once(db)
                except Exception as error:
                    print(f'collect round failed: {error}', flush=True)
                time.sleep(max(5, POLL_INTERVAL - (time.time() - started)))

        threading.Thread(target=loop, daemon=True).start()
    serve(db, host=args.host, port=args.port, live_sales=LiveSales() if args.live_details else None,
          selken_cache=args.selken_cache)


if __name__ == '__main__':
    main()
