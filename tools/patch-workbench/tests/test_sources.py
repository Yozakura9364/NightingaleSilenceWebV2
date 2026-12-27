import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from patchwb.domains import Comparison, Delta, overview, run
from patchwb.excel import Header, plain
from patchwb.sources import CsvDataset, ExdDataset, HeaderNames, Table, open_dataset, packed, read_standard, write_baseline
from patchwb.util import Incomparable, WorkbenchError, Writer

from . import fixtures as fx


class Memory(ExdDataset):
    """把字典当客户端用。"""

    def __init__(self, files, label='内存', build='2026.01.01'):
        super().__init__(dict(build=build), label, HeaderNames([]))
        self.files, self.reads = files, []

    def contains(self, path):
        return path in self.files

    def read(self, path):
        self.reads.append(path)
        return self.files[path]


def client(first, second=None, columns=fx.TEXT_COLUMNS, **more):
    files = {'exd/root.exl': b'EXLT,2\r\nThing,1\r\n', 'exd/thing.exh': fx.exh(columns, 8, ((0, 100), (100, 100))),
             'exd/thing_0_chs.exd': fx.exd(first), 'exd/thing_100_chs.exd': fx.exd(second or {})}
    return Memory(files, **more)


class ExcelTest(unittest.TestCase):
    def test_columns_strings_and_shared_bits(self):
        header = Header(fx.exh([(0, 0), (7, 4), (0x19, 8), (0x1B, 8), (5, 10)], 12))
        row = struct.pack('>IIBxH', 0, 70000, 0b100, 513) + '名字'.encode() + b'\0'
        self.assertEqual(list(header.rows(fx.exd({7: row}))), [(7, ('名字'.encode(), 70000, 0, 1, 513))])
        self.assertEqual(header.types, ['str', 'uint32', 'bit&01', 'bit&04', 'uint16'])

    def test_subrows_get_their_own_keys(self):
        header = Header(fx.exh([(5, 0)], 2, subrows=True))
        rows = [struct.pack('>HH', 0, 11), struct.pack('>HH', 1, 12)]
        self.assertEqual(dict(header.rows(fx.exd({5: rows}))), {'5.0': (11,), '5.1': (12,)})

    def test_control_codes(self):
        self.assertEqual(plain('甲'.encode() + b'\x02\x10\x01\x03' + '乙'.encode()), '甲\n乙')
        self.assertEqual(plain(b'\x02\x48\x04\xf2\x01\xf4\x03x'), '{48}x')
        self.assertEqual(plain(b'a\x02\x48'), 'a{?}H')  # 截断的控制符不能让整张表读不出来

    def test_uncompressed_block_uses_real_length(self):
        import io
        packer = zlib.compressobj(wbits=-15)
        small = packer.compress(b'B' * 50) + packer.flush()
        plain_block = struct.pack('<4I', 16, 0, 32000, 10) + b'A' * 10 + b'JUNK' * 40
        blocks = struct.pack('<IHH', 0, 0, 10) + struct.pack('<IHH', len(plain_block), 0, 50)
        size = 24 + len(blocks)
        blob = struct.pack('<6I', size, 2, 60, 0, 0, 2) + blocks + plain_block + struct.pack('<4I', 16, 0, len(small), 50) + small
        self.assertEqual(read_standard(io.BytesIO(blob), 0), b'A' * 10 + b'B' * 50)


class DatasetTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_only_changed_pages_are_parsed(self):
        same = {1: fx.text_row(b'one')}
        old, new = client(same, {100: fx.text_row(b'x')}), client(same, {100: fx.text_row(b'y'), 101: fx.text_row(b'z')})
        comparison = Comparison({}, old, new)
        old.parts(), new.parts()
        old.reads.clear()
        delta = comparison.delta('Thing')
        self.assertEqual((delta.added, delta.removed, delta.changed), ([101], [], [100]))
        self.assertNotIn('exd/thing_0_chs.exd', old.reads)

    def test_changed_layout_is_incomparable_not_a_wall_of_changes(self):
        new = client({1: fx.text_row(b'one')})
        new.files['exd/thing.exh'] = fx.exh([(0, 0), (5, 4)], 8, ((0, 100), (100, 100)))
        comparison = Comparison({}, client({1: fx.text_row(b'two')}), new)
        with self.assertRaises(Incomparable):
            comparison.delta('Thing')
        self.assertIn('列结构', overview(comparison)['changed'][0]['reason'])

    def test_missing_sheets_are_reported_as_incomparable(self):
        result = run(Comparison({}, client({}), client({1: fx.text_row(b'a')})), '装备')
        self.assertFalse(result['comparable'])
        self.assertIn('Item', result['reason'])

    def test_baseline_round_trip_and_damage(self):
        source, writer = client({1: fx.text_row('甲'.encode(), 5)}), Writer(self.root)
        path = write_baseline(source, writer, '2026.01.01.zip')
        config = dict(datasets=dict(留底=dict(path=str(path))), headerSources=[])
        kept = open_dataset(config, '留底')
        self.addCleanup(kept.zip.close)
        self.assertEqual((kept.build, kept.fingerprint()), ('2026.01.01', source.fingerprint()))
        self.assertEqual(Comparison({}, kept, source).changed_sheets, [])
        kept.expected, kept._parts = 'x', None
        with self.assertRaisesRegex(WorkbenchError, '不一致'):
            kept.parts()

    def test_csv_manifest_is_enforced(self):
        sheets = dict(Item=(['Name'], ['str'], {1: ['甲']}))
        good = CsvDataset(dict(path=fx.csv_batch(self.root / 'a', sheets, '2026.01.01')), 'a')
        self.assertEqual((good.build, good.table('Item').rows), ('2026.01.01', {1: ('甲',)}))
        bad = CsvDataset(dict(path=fx.csv_batch(self.root / 'b', sheets, '2026.01.01', corrupt='Item')), 'b')
        with self.assertRaisesRegex(WorkbenchError, '摘要不一致'):
            bad.parts()

    def test_different_sources_are_refused(self):
        batch = CsvDataset(dict(path=fx.csv_batch(self.root / 'a', dict(Item=(['Name'], ['str'], {})), '1')), 'a')
        with self.assertRaisesRegex(WorkbenchError, '来源格式不同'):
            Comparison({}, batch, client({}))

    def test_model_notations_agree(self):
        self.assertEqual(packed('8, 43, 0, 0'), str(43 << 16 | 8))
        self.assertEqual(packed('2818056'), '2818056')

    def test_whole_column_changes_are_recognised(self):
        old = {k: (k, 0) for k in range(1200)}
        new = {k: (k + (k == 5), 9) for k in range(1200)}
        delta = Delta('T', Table('T', ['a', 'b'], [], old, []), Table('T', ['a', 'b'], [], new, []))
        self.assertEqual(delta.mass, {1})
        self.assertEqual([k for k in delta.changed if set(delta.fields(k)) - delta.mass], [5])
