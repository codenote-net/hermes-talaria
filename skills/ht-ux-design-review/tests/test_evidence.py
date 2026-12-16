import hashlib
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from evidence import stage


def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))


def png(width=2, height=1, shade=0, *, pixels=None, extra=b''):
    header = struct.pack('>IIBBBBB', width, height, 8, 0, 0, 0, 0)
    if pixels is None:
        pixels = zlib.compress((b'\0' + bytes([shade]) * width) * height)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + extra
            + chunk(b'IDAT', pixels) + chunk(b'IEND', b''))


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.out = self.root / 'private'
        self.out.mkdir(mode=0o700)
        self.manifest = self.root / 'bundle.json'
        self.before = self.root / 'sensitive-original.png'
        self.after = self.root / 'shots' / 'sensitive-change.png'
        self.after.parent.mkdir()
        self.before.write_bytes(png())
        self.after.write_bytes(png(shade=255))
        self.pair = dict(id='results-1', route='/search', state='検索結果', viewport='390x844',
                         theme='dark', locale='ja', scale=2, before=self.before.name,
                         after='shots/' + self.after.name, action='Tap search', result='List appears')
        self.new = dict(self.pair, id='detail', new=True, route='/detail', scale=1.5)
        del self.new['before'], self.new['action'], self.new['result']
        self.bundle = dict(version=1, goal='記事を開く', cases=[self.pair, self.new])

    def load(self):
        return stage(self.out, evidence=self.manifest, before=None, after=None, goal=None)

    def submit(self, bundle):
        self.manifest.write_text(json.dumps(bundle), encoding='utf-8')
        return self.load()

    def test_direct_pair_is_private_ordered_and_hashed(self):
        result = stage(self.out, before=self.before, after=self.after, goal='Search', evidence=None)
        self.assertEqual(set(result), {'goal', 'cases', 'gaps'})
        self.assertEqual(result['goal'], 'Search')
        self.assertEqual(result['gaps'], [])
        case, = result['cases']
        self.assertEqual(case['id'], 'direct')
        self.assertIs(case['new'], False)
        for key in ('route', 'state', 'viewport', 'theme', 'locale', 'scale'):
            self.assertEqual(case[key], 'unknown')
        self.assertEqual([i['side'] for i in case['images']], ['before', 'after'])
        for index, source in enumerate((self.before, self.after)):
            image = case['images'][index]
            self.assertEqual(image['name'], f'{index + 1:02}.png')
            copy = self.out / image['name']
            self.assertEqual(copy.read_bytes(), source.read_bytes())
            self.assertFalse(copy.samefile(source))
            self.assertEqual(copy.stat().st_mode & 0o077, 0)
            self.assertEqual(image['sha256'], hashlib.sha256(copy.read_bytes()).hexdigest())
            self.assertEqual((image['width'], image['height']), (2, 1))
        self.assertNotIn('sensitive', json.dumps(result))
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_direct_after_only(self):
        result = stage(self.out, before=None, after=self.after, goal='Browse', evidence=None)
        case, = result['cases']
        self.assertIs(case['new'], True)
        self.assertEqual([i['side'] for i in case['images']], ['after'])

    def test_exclusive_sources_and_required_goal(self):
        self.manifest.write_text(json.dumps(self.bundle), encoding='utf-8')
        for before, after, goal, manifest in [
            (None, None, None, None), (self.before, None, 'Browse', None),
            (None, self.after, ' ', None), (self.before, self.after, None, None),
            (None, None, 'Override', self.manifest), (None, self.after, None, self.manifest),
            (self.before, None, None, self.manifest),
        ]:
            with self.subTest(goal=goal, after=after), self.assertRaises(ValueError):
                stage(self.out, before=before, after=after, goal=goal, evidence=manifest)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_mixed_manifest_preserves_order_and_shared_context(self):
        result = self.submit(self.bundle)
        self.assertEqual(result['goal'], self.bundle['goal'])
        self.assertEqual(result['gaps'], [])
        first, second = result['cases']
        self.assertEqual({k: v for k, v in first.items() if k != 'images'},
                         {k: v for k, v in dict(self.pair, new=False).items() if k not in ('before', 'after')})
        self.assertEqual([i['side'] for i in first['images']], ['before', 'after'])
        self.assertEqual(second['id'], 'detail')
        self.assertTrue(second['new'])
        self.assertNotIn('action', second)
        self.assertEqual([i['name'] for i in second['images']], ['03.png'])
        self.assertNotIn('sensitive', json.dumps(result))

    def test_identical_images_and_eight_image_boundary(self):
        self.after.write_bytes(self.before.read_bytes())
        cases = [dict(self.pair, id=f'case_{i}', scale='2x') for i in range(4)]
        result = self.submit(dict(self.bundle, cases=cases))
        self.assertEqual(result['gaps'], [])
        images = [image for case in result['cases'] for image in case['images']]
        self.assertEqual([i['name'] for i in images], [f'{i:02}.png' for i in range(1, 9)])
        self.assertEqual(len({i['sha256'] for i in images}), 1)

    def test_malformed_manifest_and_non_regular_file(self):
        duplicate = json.dumps(self.bundle).replace('"version": 1', '"version": 2, "version": 1')
        for data in (b'\xff', b'{', duplicate.encode(), b' ' * 65536 + json.dumps(self.bundle).encode()):
            self.manifest.write_bytes(data)
            with self.assertRaises(ValueError):
                self.load()
        self.manifest.unlink()
        for path in (self.manifest, self.root):
            with self.assertRaises(ValueError) as caught:
                stage(self.out, evidence=path, before=None, after=None, goal=None)
            self.assertNotIn(str(self.root), str(caught.exception))

    def test_bad_bundle_or_ambiguous_case_rejected_before_writing(self):
        bad_cases = [dict(self.new, **update) for update in (
            {'id': self.pair['id']}, {'id': '../wrong'}, {'id': None}, {'id': 'x' * 65},
            {'new': 1}, {'before': self.before.name}, {'unknown': 'extra'}, {'action': 4},
            {'state': 'a\nb'}, {'state': '\ud800'}, {'locale': 'あ' * 512}, {'route': ''},
            {'scale': False}, {'scale': 0}, {'scale': float('inf')}, {'viewport': [2, 1]},
            {'scale': '0x'}, {'scale': 'huge'}, {'scale': 'NaN'},
        )]
        bad_cases.append({k: v for k, v in self.new.items() if k != 'theme'})
        bad = [None, [], {}, dict(self.bundle, version=True), dict(self.bundle, version=2),
               dict(self.bundle, extra='no'), dict(self.bundle, goal='x' * 2049),
               dict(self.bundle, cases=[]), dict(self.bundle, cases='no')]
        bad.extend(dict(self.bundle, cases=[self.pair, case]) for case in bad_cases + [None])
        for index, bundle in enumerate(bad):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.submit(bundle)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_missing_pair_sides_and_mismatched_dimensions_are_gaps(self):
        (self.root / 'wide.png').write_bytes(png(width=3))
        no_before = {k: v for k, v in self.pair.items() if k != 'before'}
        cases = [no_before, dict(self.pair, id='missing', after='secret.png'),
                 dict(self.pair, id='wrong-size', after='wide.png'), self.new]
        result = self.submit(dict(self.bundle, cases=cases))
        self.assertEqual([case['id'] for case in result['cases']], ['detail'])
        self.assertEqual(len(result['gaps']), 3)
        for case, gap in zip(cases, result['gaps']):
            self.assertIn(case['id'], gap)
        self.assertNotIn('secret.png', json.dumps(result))
        self.assertEqual([p.name for p in self.out.iterdir()], ['01.png'])

    def test_manifest_paths_must_stay_beneath_manifest_without_symlinks(self):
        (self.root / 'link.png').symlink_to(self.after)
        (self.root / 'alias').symlink_to(self.after.parent, target_is_directory=True)
        os.mkfifo(self.root / 'pipe.png')
        for ref in (str(self.after), f'../{self.root.name}/{self.before.name}',
                    'shots/../' + self.before.name, 'link.png', 'alias/' + self.after.name,
                    'pipe.png', 'shots', 'https://example.invalid/a.png', None, ['bad']):
            with self.subTest(ref=ref):
                result = self.submit(dict(self.bundle, cases=[dict(self.pair, after=ref)]))
                self.assertEqual(result['cases'], [])
                self.assertEqual(len(result['gaps']), 1)
                self.assertNotIn('sensitive', json.dumps(result))
        self.assertEqual(list(self.out.iterdir()), [])

    def test_bad_png_never_stages_the_other_half(self):
        data = png()
        for index, bad in enumerate((b'not png', data[:24], data[:-12], data + b'junk',
                                     data[:-1] + b'\0', png(width=0), png(width=10000),
                                     png(pixels=b'bad zlib'), png(pixels=zlib.compress(b'\0')),
                                     data + bytes(4 * 1024 * 1024))):
            with self.subTest(index=index):
                self.after.write_bytes(bad)
                result = stage(self.out, before=self.before, after=self.after, goal='Read', evidence=None)
                self.assertEqual(result['cases'], [])
                self.assertEqual(len(result['gaps']), 1)
                self.assertEqual(list(self.out.iterdir()), [])

    def test_bundle_transport_limits_apply_before_writing(self):
        cases = [dict(self.new, id=f'step-{i}') for i in range(9)]
        with self.assertRaises(ValueError):
            self.submit(dict(self.bundle, cases=cases))
        self.after.write_bytes(png(extra=chunk(b'tEXt', b'Note\0' + b'a' * (3 * 1024 * 1024))))
        with self.assertRaises(ValueError):
            self.submit(dict(self.bundle, cases=cases[:4]))
        self.assertEqual(list(self.out.iterdir()), [])
