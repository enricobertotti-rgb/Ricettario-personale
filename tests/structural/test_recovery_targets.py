import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('recovery_qa', Path(__file__).resolve().parents[2] / 'tools/sapore_public_qa.py')
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)

class RecoveryTargetsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = Path.cwd()
        os.chdir(self.tmp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'test')
        Path('app/data').mkdir(parents=True)
        self.feed = {'schema': 'sapore.app.published.v1', 'recipes': []}
        self.save()
        self.base = self.commit()
    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()
    def git(self, *args):
        return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL).decode().strip()
    def save(self):
        Path(qa.FEED).write_text(json.dumps(self.feed))
    def commit(self):
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture')
        return self.git('rev-parse', 'HEAD')
    def row(self, rid):
        return {'id': rid, 'name': rid, 'ingredients':['x'], 'steps':['y'], 'reviewedRecordSha256':'a'*64}
    def release(self):
        self.feed['recipes'] = [self.row('first'), self.row('second')]
        self.save()
        return self.commit()
    def technical(self, i):
        Path('signal.json').write_text(str(i))
        return self.commit()
    def selected(self):
        # Exercise the actual prepare entrypoint, with unrelated asset hashing isolated.
        commit = self.git('rev-parse', 'HEAD')
        for path in ['app/data/approved-r4-1.json','app/index.html','app/layout-r3.js','app/layout-r3.css','app/category-index.js','app/category-index.css','app/data/recovered-photos.js']:
            Path(path).write_text('fixture')
        with patch.dict(os.environ, {'SAPORE_PUBLIC_COMMIT':commit}):
            return qa.prepare()
    def test_signal_descendant_keeps_entire_release(self):
        self.release(); self.technical(1)
        self.assertEqual([x['source_id'] for x in self.selected()['recipes']], ['first','second'])
    def test_multiple_technical_descendants(self):
        self.release()
        for i in range(4): self.technical(i)
        self.assertEqual(len(self.selected()['recipes']), 2)
    def test_direct_release_unchanged(self):
        self.release()
        self.assertEqual(len(self.selected()['recipes']), 2)
    def test_latest_release_only(self):
        self.release(); self.technical(1)
        self.feed['recipes'].append(self.row('third')); self.save(); self.commit(); self.technical(2)
        self.assertEqual([x['source_id'] for x in self.selected()['recipes']], ['third'])
    def test_removal_preserved(self):
        self.release(); self.feed['recipes'].pop(); self.save(); self.commit(); self.technical(1)
        self.assertEqual(self.selected()['absent_ids'], ['second'])
    def test_modified_revision_preserved(self):
        self.release(); self.feed['recipes'][1]['steps']=['changed']; self.save(); self.commit(); self.technical(1)
        self.assertEqual([x['source_id'] for x in self.selected()['recipes']], ['second'])
    def test_shallow_boundary_fails_closed(self):
        self.release(); self.technical(1)
        Path('.git/shallow').write_text(self.git('rev-parse','HEAD^')+'\n')
        with self.assertRaises((ValueError, subprocess.CalledProcessError)): self.selected()
    def test_long_signal_history_and_format_only_feed_change_preserve_release(self):
        release = self.release()
        Path(qa.FEED).write_text(json.dumps(self.feed, indent=2))
        self.commit()
        for i in range(40):
            self.technical(i)
        target = self.selected()
        self.assertEqual(target['release_commit'], release)
        self.assertEqual(target['release_parent'], self.base)
        self.assertEqual([x['source_id'] for x in target['recipes']], ['first', 'second'])

    def test_merge_uses_first_parent_release_delta(self):
        main = self.git('branch', '--show-current')
        self.git('checkout', '-qb', 'technical')
        self.technical(1)
        self.git('checkout', main)
        release = self.release()
        self.git('merge', '--no-ff', '-qm', 'merge technical', 'technical')
        self.assertEqual(self.selected()['release_commit'], release)


if __name__ == '__main__': unittest.main()
