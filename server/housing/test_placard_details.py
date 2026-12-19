import unittest
from placard_details import cached_detail, native_detail, preferred_details

NOW = 1800000000
KEY = dict(territoryId=339, ward=1, plot=7)

class DetailTests(unittest.TestCase):
    def source(self, **overrides):
        return dict(Server=1192, Area=0, Slot=0, ID=7, PurchaseType=2, RegionType=2,
                    State=1, Participate=3, UpdateTime=NOW-60, FirstSeen=NOW-100,
                    EndTime=NOW+1000, owner="private", **overrides)

    def test_cached_details_are_explicit_and_whitelisted(self):
        result = cached_detail(self.source(), 1192, NOW)
        self.assertEqual(result, {**KEY, 'phase':'entry', 'entries':3, 'audience':'individual',
            'detailAt':(NOW-60)*1000, 'endsAt':(NOW+1000)*1000, 'validUntil':(NOW+1000)*1000})
        for fields in ({'UpdateTime':NOW-90000},{'EndTime':NOW-1},{'State':0},
                       {'FirstSeen':NOW-30},{'Server':1176},{'PurchaseType':1},{'Slot':30}):
            self.assertIsNone(cached_detail({**self.source(),**fields},1192,NOW))
        self.assertIsNone(cached_detail({**self.source(),'Participate':0},1192,NOW)['entries'])
        self.assertIsNone(cached_detail({**self.source(),'State':3},1192,NOW)['entries'])
        self.assertEqual(cached_detail({**self.source(),'State':3},1192,NOW)['phase'],'upcoming')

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

if __name__ == '__main__':
    unittest.main()
