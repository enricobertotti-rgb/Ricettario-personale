import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('public_qa', Path(__file__).resolve().parents[2] / 'tools/sapore_public_qa.py')
qa = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(qa)

class RegressionTargetsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'regressions.json'
        self.feed = {'schema': 'sapore.app.published.v1', 'recipes': [self.row('colon:id'), self.row('plain')]}
    def tearDown(self): self.tmp.cleanup()
    def row(self, id): return {'id': id, 'name': id, 'reviewedRecordSha256': 'a'*64, 'ingredients':['x'], 'steps':['y']}
    def config(self, ids): self.path.write_text(json.dumps({'schema':'sapore.qa.regressions.v1','recipe_ids':ids}))
    def test_delta_preserved_regressions_added(self):
        self.config(['colon:id', 'plain'])
        target = qa.make_target({'schema':self.feed['schema'],'recipes':[self.row('plain')]}, self.feed)
        result = qa.add_regression_targets(target,self.feed,self.path)
        self.assertEqual([x['source_id'] for x in result['recipes']],['colon:id','plain'])
        self.assertEqual(result['scope'],'release-delta+regressions')
    def test_unknown_id_fails_closed(self):
        self.config(['missing'])
        with self.assertRaises(ValueError): qa.add_regression_targets({'recipes':[]},self.feed,self.path)
    def test_duplicate_id_fails(self):
        self.config(['plain','plain'])
        with self.assertRaises(ValueError): qa.add_regression_targets({'recipes':[]},self.feed,self.path)
    def test_retains_removals(self):
        self.config(['plain'])
        result = qa.add_regression_targets({'recipes':[], 'absent_ids':['removed']},self.feed,self.path)
        self.assertEqual(result['absent_ids'],['removed'])
    def test_missing_config_keeps_target(self):
        target={'recipes':[]}
        self.assertIs(qa.add_regression_targets(target,self.feed,self.path),target)
    def test_optional_display_fields_are_bound_to_the_public_snapshot(self):
        row = self.feed['recipes'][0]
        row.update(notes=['First', 'Second'], safety_notes='Keep cool', variants='Alternative',
                   originalTimes='Preparation 8 minutes; rest one hour')
        target = qa.make_target({'schema': self.feed['schema'], 'recipes': []}, self.feed)
        display = target['recipes'][0]['display_fields']
        self.assertEqual(display['notes'], ['First', 'Second'])
        self.assertEqual(display['safety_notes'], 'Keep cool')
        self.assertEqual(display['variants'], 'Alternative')
        self.assertEqual(display['originalTimes'], row['originalTimes'])
        self.assertIsNone(display['prep'])

if __name__ == '__main__': unittest.main()
