import unittest
from unittest.mock import patch
from collector import LiveSales
import json
from io import BytesIO
from unittest.mock import Mock
from placard_details import DAY, local_placards, query_details, sale_vacancies
from placard_details import phase_window, cached_detail, native_detail, preferred_details

NOW = 1800000000
END = phase_window(NOW)[2]
KEY = dict(territoryId=339, ward=1, plot=7)

class DetailTests(unittest.TestCase):
    def source(self, **overrides):
        return dict(Server=1192, Area=0, Slot=0, ID=7, PurchaseType=2, RegionType=2,
                    State=1, Participate=3, UpdateTime=NOW-60, FirstSeen=NOW-100,
                    EndTime=END, owner="private", **overrides)

    def test_local_cache_only_uses_same_placard_in_this_phase(self):
        at = (NOW-100)*1000
        address = dict(Region='cn', WorldId=1169, DistrictId=339, Ward=27)
        plot = dict(**address, Plot=10, Entries=0, Coverage='plot', Status='vacant', Phase='entry',
                    Purchase='lottery', EntriesObservedAt=at, PhaseObservedAt=at, ObservedAt=at)
        def read(rows, world=1169, now=NOW, peaks=None):
            file = Mock()
            file.open.return_value = BytesIO(json.dumps({
                'Version': 2, 'Wards': [{'Ward': address, 'Plots': rows}]
            }).encode())
            return local_placards(file, world, now, peaks)
        self.assertEqual(read([plot])[0]['entries'], 0)
        self.assertEqual(read([plot], 1042), [])
        self.assertEqual(read([plot], now=END), [])
        self.assertEqual(read([plot, plot]), [])
        # Selken retains the two original sign timestamps on a vacant ward rescan.
        rescan = {**plot, 'Coverage': 'ward', 'ObservedAt': at + 5000}
        self.assertEqual(read([rescan]), read([plot]))
        self.assertEqual(read([{**rescan, 'Entries': 7}])[0]['entries'], 7)
        peaks = {}
        high = read([{**plot, 'Entries': 9}], peaks=peaks)
        self.assertEqual(read([rescan], peaks=peaks), high)
        self.assertEqual(read([{**rescan, 'Status': 'occupied'}], peaks=peaks), [])
        self.assertEqual(read([rescan], peaks=peaks)[0]['entries'], 0)
        for changes in ({'ObservedAt': at-1}, {'ObservedAt': NOW*1000+1}, {'Status': 'occupied'},
                        {'PhaseObservedAt': None}, {'EntriesObservedAt': at-1}, {'Entries': None},
                        {'EntriesObservedAt': at-9*86400000, 'PhaseObservedAt': at-9*86400000}):
            self.assertEqual(read([{**rescan, **changes}]), [])
        for fields in ({'Status':'occupied'}, {'Coverage':'other'}, {'WorldId':1042}, {'Entries':None},
                       {'ObservedAt':at+1},
                       {'EntriesObservedAt':at-1}, {'Phase':'results'}, {'Ward':26}, {'Entries':False}):
            self.assertEqual(read([{**plot, **fields}]), [])
        file = Mock()
        file.open.return_value = BytesIO(b'{')
        self.assertEqual(local_placards(file, 1169, NOW), [])

    def test_on_demand_world_cache_and_failure_backoff(self):
        source = LiveSales()
        with patch('collector.time.monotonic', return_value=1) as clock, patch(
                'collector.get_json', side_effect=[[self.source()], TimeoutError(), [], [self.source()]]) as fetch:
            rows = source.get(1192)
            self.assertEqual(rows, source.get(1192))
            self.assertEqual(fetch.call_count, 1)
            clock.return_value = 121
            self.assertIsNone(source.get(1192))
            self.assertIsNone(source.get(1192))
            self.assertEqual(fetch.call_count, 2)
            clock.return_value = 241
            self.assertEqual(source.get(1192), [])
            self.assertIsNone(source.get(1042))

    def test_sales_follow_the_whole_cycle_independently_of_placards(self):
        start = phase_window(NOW)[0]
        now = start + 8 * DAY
        sale = dict(Server=1192, Area=4, Slot=29, ID=60, PurchaseType=1, LastSeen=start)
        rows = [sale, self.source(LastSeen=now, Price=0)]
        self.assertEqual(sale_vacancies(rows, 1192, now), [
            {**KEY, 'purchase':'lottery', 'lastSeenAt':now*1000, 'firstSeenAt':(NOW-100)*1000},
            dict(territoryId=979, ward=30, plot=60, purchase='firstCome', lastSeenAt=start*1000),
        ])
        self.assertIsNone(sale_vacancies(rows, 1192, start + 9 * DAY))
        self.assertIsNone(sale_vacancies(None, 1192, now))
        self.assertEqual(sale_vacancies([], 1192, now), [])

    def test_sales_reject_invalid_addresses_times_and_purchase_but_allow_unknown_first_seen(self):
        row = self.source(LastSeen=NOW)
        for overrides in ({'Server':1042}, {'Area':-1}, {'Area':5}, {'Slot':30}, {'Slot':False},
                          {'ID':0}, {'ID':61}, {'PurchaseType':True}, {'PurchaseType':0},
                          {'PurchaseType':3}, {'LastSeen':0}, {'LastSeen':NOW+1}, {'LastSeen':str(NOW)}):
            self.assertIsNone(sale_vacancies([{**row, **overrides}], 1192, NOW))
        for first in (None, 0, NOW+1, False):
            self.assertEqual(sale_vacancies([{**row, 'FirstSeen':first}], 1192, NOW),
                             [{**KEY, 'purchase':'lottery', 'lastSeenAt':NOW*1000}])
        older = {**row, 'LastSeen':NOW-1, 'PurchaseType':1}
        self.assertEqual(sale_vacancies([older, row, row, older], 1192, NOW),
                         sale_vacancies([row], 1192, NOW))

    def test_live_snapshot_matches_one_address_only_and_preserves_native_zero(self):
        sale = self.source()
        native = dict(region='cn',worldId=1192,districtId=339,ward=1,plot=7,
                      observedAt=(NOW-10)*1000,status='vacant',coverage='plot',
                      phase='entry',phaseEndsAt=END*1000,entries=0)
        self.assertEqual(query_details(None, [], 1192, NOW, [sale, sale]), [])
        self.assertEqual(query_details(None, [], 1042, NOW, [sale]), [])
        own = query_details(None, [native], 1192, NOW, [sale])[0]
        self.assertEqual((own['entries'], own['validUntil']), (0, END*1000))
        high = {**native, 'entries': 11, 'observedAt': (NOW-30)*1000}
        for group in ([high, native], [native, high]):
            row, = query_details(None, group, 1192, NOW, [sale])
            self.assertEqual((row['entries'], row['detailAt']), (11, high['observedAt']))
        self.assertEqual(query_details(None, [], 1192, NOW, [sale])[0]['entries'], 3)
        self.assertEqual(query_details(None, [], 1192, END, [sale]), [])

    def test_cached_details_are_explicit_and_whitelisted(self):
        result = cached_detail(self.source(), 1192, NOW)
        self.assertEqual(result, {**KEY, 'price':None, 'phase':'entry', 'entries':3, 'audience':'individual',
            'detailAt':(NOW-60)*1000, 'endsAt':(END)*1000, 'validUntil':(NOW-60+86400)*1000})
        for fields in ({'UpdateTime':NOW-90000},{'EndTime':NOW-1},{'State':0},
                       {'FirstSeen':NOW-30},{'Server':1176},{'PurchaseType':1},{'Slot':30}):
            self.assertIsNone(cached_detail({**self.source(),**fields},1192,NOW))
        self.assertIsNone(cached_detail({**self.source(),'Participate':0},1192,NOW)['entries'])
        self.assertIsNone(cached_detail({**self.source(),'State':3},1192,NOW))

    def test_native_zero_is_preserved_and_takes_priority(self):
        native = native_detail(dict(region='cn',worldId=1192,districtId=339,ward=1,plot=7,
            observedAt=(NOW-20)*1000,status='vacant',coverage='plot',phase='entry',entries=0),1192,NOW)
        self.assertEqual(native['entries'],0)
        self.assertEqual(native['validUntil'],(NOW+280)*1000)
        backup = cached_detail(self.source(),1192,NOW)
        self.assertEqual(preferred_details([backup], [native]), [
            {**native, 'audience':'individual', 'endsAt':backup['endsAt'], 'validUntil':native['validUntil']}
        ])
        self.assertEqual(preferred_details([backup], [{**native,'phase':'upcoming','entries':None}])[0]['endsAt'],None)

    def test_scan_only_never_provides_lottery_fields(self):
        row = {**self.source(), 'State':0, 'UpdateTime':0, 'EndTime':0,
               'LastSeen':NOW-1, 'Price':3000000, 'Area':4, 'Slot':29}
        result = cached_detail(row, 1192, NOW)
        self.assertEqual((result['territoryId'], result['ward'], result['plot']), (979, 30, 7))
        self.assertEqual((result['price'], result['audience']), (3000000, 'individual'))
        self.assertNotIn('detailAt', result)
        for key in ('phase', 'entries', 'endsAt'):
            self.assertIsNone(result[key])
        first_only = {**row, 'Price':0, 'RegionType':0}
        self.assertEqual(cached_detail(first_only, 1192, NOW)['firstSeenAt'], (NOW-100)*1000)
        self.assertIsNone(cached_detail({**first_only, 'FirstSeen':0}, 1192, NOW))
        self.assertIsNone(cached_detail({**row, 'LastSeen':NOW-86400}, 1192, NOW))

    def test_phase_and_deadline_must_match_calendar(self):
        for fields in ({'EndTime':END+1}, {'EndTime':END-1}, {'State':2},
                       {'UpdateTime':phase_window(NOW)[0]-1, 'FirstSeen':0}):
            self.assertIsNone(cached_detail({**self.source(), **fields}, 1192, NOW))

    def test_native_price_audience_and_explicit_zero_win(self):
        own = dict(region='cn', worldId=1192, districtId=339, ward=1, plot=7,
                   observedAt=(NOW-20)*1000, status='vacant', coverage='plot',
                   phase='entry', price=4000000, audience='freeCompany', entries=0)
        other = cached_detail(self.source(Price=3000000), 1192, NOW)
        row = preferred_details([other], [native_detail(own, 1192, NOW)])[0]
        self.assertEqual((row['price'], row['audience'], row['entries']), (4000000, 'freeCompany', 0))
        self.assertIsNone(preferred_details([], [native_detail(own, 1192, NOW)])[0]['entries'])
        no_phase = {**own, 'phase':None, 'entries':None}
        row = preferred_details([other], [native_detail(no_phase, 1192, NOW)])[0]
        self.assertEqual((row['price'], row['entries'], row['endsAt']), (4000000, 3, END*1000))

if __name__ == '__main__':
    unittest.main()
