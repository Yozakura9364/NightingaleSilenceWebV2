import contextlib, functools, io, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

home = Path(__file__).resolve().parent
sys.path.insert(0, str(home))
import batch as b


class Fake:
    def __init__(self):
        self.clears = 0
        self.pages = []
        self.model = SimpleNamespace(cache_clear=self.clear)

    def clear(self):
        self.clears += 1

    def page(self, v, n):
        self.pages.append((v, n))
        return SimpleNamespace(shape=(80, 30, 3), tag=(v, n))


def fake_analysis(im, a):
    return [[[1,2,3,4,5,6,7,8], .9001, f"test{im.tag}{a}", .5555, [.5555]]]


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        root = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.cache = Path(root)
        self.stack.enter_context(patch.object(b, 'CACHE', self.cache))
        self.fake = Fake()
        self.get = functools.lru_cache(1)(lambda: self.fake)
        self.stack.enter_context(patch.object(b, 'engine', self.get))
        self.stack.enter_context(patch.object(b, 'analyze', fake_analysis))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def test_target_pages(self):
        self.assertEqual(b.select_pages("8"), b.samples[:8])
        self.assertEqual(len(b.select_pages("all")), 930)
        self.assertEqual(b.select_pages("2-012,1-50,2-12"), [(2, 12), (1, 50)])
        for invalid in ("0", "31", "", "4-2", "1-311", "1-0", "2-5,"):
            with self.subTest(invalid=invalid), self.assertRaises(b.argparse.ArgumentTypeError):
                b.select_pages(invalid)

    def test_grouping_and_dedup(self):
        pages=[(1,2),(2,8)]
        b.run(iter(pages+[pages[0]]))
        self.assertEqual(self.fake.pages, pages*3)
        self.assertEqual(self.fake.clears, 3)
        self.assertEqual(len(b.read(2,8)["passes"]), 3)
        self.assertEqual(b.read(2,8)["size"], [30,80])

    def test_skip_completed(self):
        b.save(1,1,dict(v=1,n=1,passes=[[],[],[]],size=[30,80]))
        before=b.path(1,1).stat().st_mtime_ns
        b.run([(1,1)],3)
        self.assertEqual(self.get.cache_info().currsize,0)
        self.assertEqual(b.path(1,1).stat().st_mtime_ns,before)

    def test_resume_partial(self):
        b.run([(1,1)],1)
        b.run([(1,2)],2)
        self.fake.pages.clear()
        b.run([(1,1),(1,2),(1,3)])
        self.assertEqual(self.fake.pages,[(1,3),(1,1),(1,3),(1,1),(1,2),(1,3)])
        for n in (1,2,3):
            self.assertEqual(len(b.read(1,n)['passes']),3)

    def test_interruption(self):
        def fail_second(im,a):
            if a==1:raise RuntimeError('stop before writing')
            return fake_analysis(im,a)
        with patch.object(b,'analyze',fail_second):
            with self.assertRaises(RuntimeError):b.run([(1,1)])
        self.assertEqual(self.fake.clears,2)
        self.assertEqual(len(b.read(1,1)['passes']),1)
        self.fake.pages.clear()
        b.run([(1,1)])
        self.assertEqual(len(self.fake.pages),2)
        self.assertEqual(len(b.read(1,1)['passes']),3)

    def test_save_failure(self):
        b.run([(1,1)],1)
        before=b.path(1,1).read_bytes()
        with patch.object(b.os,"replace",side_effect=PermissionError):
            with self.assertRaises(PermissionError):b.run([(1,1)],2)
        self.assertEqual(before,b.path(1,1).read_bytes())
        with self.assertRaises(TypeError):b.save(1,1,object())
        self.assertEqual(before,b.path(1,1).read_bytes())
        self.assertEqual(list(self.cache.glob("*.part")),[])

    def test_guard_cache(self):
        b.save(2,3,dict(v=1,n=3,passes=[[]],size=[30,80]))
        with self.assertRaises(ValueError):b.run([(2,3)])
        b.save(2,3,dict(v=2,n=3,passes=[[]],size=[100,100]))
        with self.assertRaises(ValueError):b.run([(2,3)])
        for n in (0,4,-1):
            with self.assertRaises(ValueError):b.run([],n)


if __name__ == '__main__':unittest.main(verbosity=2)
