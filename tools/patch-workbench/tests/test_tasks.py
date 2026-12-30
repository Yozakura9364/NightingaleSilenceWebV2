import unittest
from collections import defaultdict

from patchwb.tasks import Board, link, npc_tasks, page, picture, task_id, text_tasks, visual_tasks, voice_tasks
from patchwb import tasks

from .fixtures import entity


class FakeLive:
    as_of, npc_images = '2026-12-27T06:00:00', {}

    def __init__(self, images=(), pages=('Data:Weapon/7.json',), entries=None, names=None, npc=None):
        self.images, self.pages, self.photos = set(images), set(pages), set()
        self.entries = entries if entries is not None else {('weapon', 7): [
            dict(title='Data:Weapon/目录.json', name='甲', aliases=[], image='甲.webp', covers=[])]}
        self.names, self.npc, self.words = names or {}, npc or {}, defaultdict(list)

    def has_image(self, name):
        return bool(name) and name.replace('\\', '/').rsplit('/', 1)[-1] in self.images

    def covers_used(self, family):
        return True

    def retired(self, title):
        return False


JOB = dict(key='weapon|w|1|0', family='weapon', category='weapon', id=7, name='甲', members=[1, 2])


def files(*names, status='ok'):
    return [dict(file=n, status=status) for n in names]


def record(**more):
    base = dict(key=JOB['key'], name='甲', family='weapon', id=7, raw=[], post=[], refs=[], unsafe=[], changed=False,
                can_receive=True, note=None)
    return {**base, **more}


def stage(rec, live=None, group=None, job=JOB):
    board = Board()
    picture(board, live or FakeLive(), job, rec, group or [entity(item=1)])
    return board, [t['list'] for t in board.tasks.values()]


class PictureTest(unittest.TestCase):
    def test_each_stage_goes_to_its_list(self):
        self.assertEqual(stage(record())[1], ['待拍'])
        self.assertEqual(stage(record(raw=files('a.png')))[1], ['待修图'])
        self.assertEqual(stage(record(post=files('a.psd')))[1], ['待修图'])
        self.assertEqual(stage(record(refs=files('D:/x/乙.png')))[1], ['待上传'])
        self.assertEqual(stage(record(unsafe=['身份不明'], refs=files('乙.png')))[1], ['待核对'])
        self.assertEqual(stage(record(changed=True, refs=files('乙.png')))[1], ['待核对'])
        done, lists = stage(record(refs=files('D:/x/甲.webp')), FakeLive(['甲.webp']))
        self.assertEqual((lists, len(done.closed)), ([], 1))

    def test_broken_images_do_not_count(self):
        board, lists = stage(record(refs=files('乙.png', status='invalid')))
        self.assertEqual(lists, ['待拍'])
        self.assertEqual(next(iter(board.tasks.values()))['evidence']['图片异常'], ['乙.png：invalid'])

    def test_route_that_cannot_receive_is_marked_uncertain(self):
        board, _ = stage(record(can_receive=False, note='没有接收流程'))
        self.assertFalse(next(iter(board.tasks.values()))['certain'])

    def test_removed_items_are_not_scheduled(self):
        board, lists = stage(record(), group=[entity(kind='删除', aspects=['下架'])])
        self.assertEqual((lists, len(board.closed)), ([], 1))


class DedupTest(unittest.TestCase):
    def test_same_model_items_share_one_job(self):
        class Shoot:
            by_item, by_id = {1: [JOB], 2: [JOB]}, {}
        group = [entity(item=2, key='Item:2', name='乙'), entity(item=1)]
        wanted, owners, orphans = link([*group, entity(key='Item:9', item=9)], Shoot)
        self.assertEqual((list(wanted), wanted[JOB['key']]['items'], len(orphans)), ([JOB['key']], [1, 2], 1))
        board, _ = stage(record(), group=owners[JOB['key']])
        self.assertEqual(len(board.tasks), 1)
        self.assertEqual({e['key'] for e in next(iter(board.tasks.values()))['entities']}, {'Item:1', 'Item:2'})

    def test_ids_are_stable_and_repeated_adds_merge(self):
        self.assertEqual(task_id('待拍', 'weapon|w|1|0'), 'bc9a3b0f86')
        board = Board()
        for _ in range(2):
            board.add('待拍', 'k', 't', [entity()], '理由', '拍', certain=False, 成图=['a'])
        board.add('待拍', 'k', 't', [entity(key='Item:2')], '另一条理由', '拍')
        task, = board.tasks.values()
        self.assertEqual((len(task['entities']), task['reasons'], task['certain'], task['evidence']),
                         (2, ['理由', '另一条理由'], True, dict(成图=['a'])))


class PageTest(unittest.TestCase):
    def lists(self, live, e):
        board = Board()
        page(board, live, JOB, [e])
        return board, sorted(t['title'] for t in board.tasks.values())

    def test_page_states(self):
        self.assertEqual(self.lists(FakeLive(), entity(item=1))[1], [])
        self.assertEqual(self.lists(FakeLive(pages=()), entity(item=1))[1], ['Data:Weapon/7.json'])
        missing = FakeLive(entries={('weapon', 8): []})
        self.assertIn('Data:Weapon/目录.json', self.lists(missing, entity(item=1))[1])

    def test_old_name_online(self):
        live = FakeLive(names={1: {'Data:Weapon/悬浮.json': '旧名'}})
        board, titles = self.lists(live, entity(item=1, kind='变更', name='新名', oldName='旧名', aspects=['名称']))
        self.assertIn('Data:Weapon/悬浮.json', titles)
        self.assertIn('线上还是“旧名”', board.tasks[task_id('待更新页面', 'Data:Weapon/悬浮.json')]['reasons'][0])


class NpcTest(unittest.TestCase):
    ROW = dict(国服名称='甲', 状态='已拍', 说明='')

    def photos(self, photo=None, raw=None, row=ROW, owner='E1'):
        class Photos:
            looks, build = {}, '1'
            comparison = type('C', (), dict(new=type('N', (), dict(build='1'))))
            rows, owner_ = {owner: row}, owner
        photos = Photos()
        photos.owner = {'E1': owner} if row else {}
        photos.photo, photos.raw = lambda r: photo, lambda r: raw
        return photos

    def lists(self, photos, uploaded=False, **more):
        live, board = FakeLive(npc={'E1': dict(title='Data:Npc/目录-1.json', name='甲', aliases=[])}), Board()
        live.npc_images = {'E1': 'x.png'} if uploaded else {}
        npc_tasks(board, live, photos, [entity('NPC', 'E1', category='人形', aspects=['外观'], appearance='s', oldName='', **more)])
        return [t['list'] for t in board.tasks.values()], board

    def test_stages(self):
        self.assertEqual(self.lists(self.photos(row=None))[0], ['待拍'])
        self.assertEqual(self.lists(self.photos(raw='r.png'))[0], ['待修图'])
        self.assertEqual(self.lists(self.photos('p.png', 'r.png'))[0], ['待上传'])
        self.assertEqual(self.lists(self.photos('p.png'), uploaded=True)[0], [])

    def test_changes_after_the_index_need_new_photos(self):
        photos = self.photos('p.png')
        photos.comparison = type('C', (), dict(new=type('N', (), dict(build='2'))))
        self.assertEqual(self.lists(photos, uploaded=True)[0], [])
        board = Board()
        npc_tasks(board, FakeLive(), photos, [entity('NPC', 'E1', kind='变更', category='人形', aspects=['外观'], appearance='s', oldName='')])
        self.assertIn('待拍', [t['list'] for t in board.tasks.values()])


class VoiceTest(unittest.TestCase):
    def lists(self, line):
        class Voices:
            def line(self, ref):
                return line

            def pages(self, ref):
                return {}
        board = Board()
        voice_tasks(board, Voices(), [entity('语音', 'a#B', name='你好', category='过场', aspects=['台词'])])
        return [t['list'] for t in board.tasks.values()]

    def test_states(self):
        ready = dict(text=dict(chs='(-甲-)你好'), audio=dict(ja='有'), clips=['c'], pending=[])
        self.assertEqual(self.lists(None), ['待上传'])
        self.assertEqual(self.lists({**ready, 'pending': ['c']}), ['待上传', '待更新页面'])
        self.assertEqual(self.lists({**ready, 'text': dict(chs='再见')}), ['待更新页面'])


class GatherTest(unittest.TestCase):
    """用替身接上数据源，确认失败隔离和“每个实体都有去向”。"""

    def setUp(self):
        self.saved = {n: getattr(tasks, n) for n in ('Live', 'Shoot', 'NpcPhotos', 'Voices', 'item_rows', 'product_tasks')}
        self.addCleanup(lambda: [setattr(tasks, n, v) for n, v in self.saved.items()])

        class Shoot:
            jobs = {JOB['key']: JOB, 'weapon|w|2|0': {**JOB, 'key': 'weapon|w|2|0', 'name': '丙'}}
            by_item, by_id = {1: [jobs[JOB['key']]], 3: [jobs['weapon|w|2|0']]}, {}

            def __init__(self, *args):
                pass

            def records(self, wanted, journal, report):
                return {JOB['key']: record()}, {'weapon|w|2|0': 'PermissionError: 占用'}

        def broken(*args):
            raise ValueError('语音索引坏了')
        live = FakeLive()
        live.folder = type('F', (), dict(name='20261227'))
        tasks.Live, tasks.Shoot, tasks.Voices = lambda config: live, Shoot, broken
        tasks.item_rows, tasks.product_tasks = lambda c: {}, lambda *a: set()

    def test_failures_stay_local_and_nothing_is_dropped(self):
        model = dict(model='1,0,0,0', sub='0,0,0,0')
        gear = [entity(item=1, **model), entity(key='Item:3', item=3, name='丙', **model),
                entity(key='Item:4', item=4, name='丁之证', model='0,0,0,0', sub='0,0,0,0')]
        voice, text = [entity('语音', 'a#B')], [dict(entity('文本', 'item#9#Name'), sheet='item', row=9)]
        diffs = {d: dict(entities=e) for d, e in (('装备', gear), ('语音', voice), ('文本', text))}
        comparison = type('C', (), dict(config=dict(repository='.'), shoot=None))
        result = tasks.gather(comparison, diffs, None, None)
        self.assertEqual(set(result['failed']), {'weapon|w|2|0', '语音取证'})
        lists = defaultdict(set)
        for t in result['tasks']:
            lists[t['list']] |= {e['key'] for e in t['entities']}
        self.assertIn('Item:1', lists['待拍'])
        self.assertLessEqual({'Item:3', 'a#B'}, lists['待核对'])
        placed = set().union(*lists.values()) | {r['key'] for r in [*result['closed'], *result['outside']]}
        self.assertEqual(placed, {'Item:1', 'Item:3', 'Item:4', 'a#B', 'item#9#Name'})
