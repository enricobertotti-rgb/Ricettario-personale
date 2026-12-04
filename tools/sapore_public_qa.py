"""Build QA targets exclusively from the deployed public Git snapshot."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

FEED = 'app/data/published-r15.json'


def index_feed(document):
    if document.get('schema') != 'sapore.app.published.v1':
        raise ValueError('unsupported public feed schema')
    rows = document['recipes']
    indexed = {row['id']: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError('duplicate public recipe IDs')
    for row in rows:
        if not row.get('ingredients') or not row.get('steps'):
            raise ValueError('incomplete public recipe')
        if not re.fullmatch(r'[0-9a-f]{64}', row.get('reviewedRecordSha256', '')):
            raise ValueError('missing reviewed digest')
    return indexed


def make_target(before, after):
    old, new = index_feed(before), index_feed(after)
    changed = [row for key, row in new.items() if old.get(key) != row]
    return {
        'recipes': [{'source_id': row['id'], 'title': row['name'],
                     'reviewed_digest': row['reviewedRecordSha256'],
                     'ingredients': row['ingredients'], 'steps': row['steps'],
                     'display_fields': {field: row.get(field) for field in (
                         'notes', 'safety_notes', 'variants', 'prep', 'cook', 'rest', 'originalTimes')}}
                    for row in changed],
        'absent_ids': sorted(old.keys() - new.keys()),
    }


def add_regression_targets(target, after, path=Path('config/sapore-qa-regressions.json')):
    if not path.exists():
        return target
    config = json.loads(path.read_text())
    if config.get('schema') != 'sapore.qa.regressions.v1':
        raise ValueError('invalid QA regression configuration')
    ids = config.get('recipe_ids')
    if not isinstance(ids, list) or len(ids) > 30 or len(ids) != len(set(ids)):
        raise ValueError('invalid QA regression IDs')
    rows = index_feed(after)
    if any(not isinstance(key, str) or key not in rows for key in ids):
        raise ValueError('QA regression recipe absent from public feed')
    selected = {row['source_id'] for row in target['recipes']}
    extra = make_target({'schema': after['schema'], 'recipes': []},
                        {'schema': after['schema'], 'recipes': [rows[key] for key in ids if key not in selected]})
    target['recipes'].extend(extra['recipes'])
    target['regression_ids'] = ids
    target['scope'] = target.get('scope', 'release-delta') + '+regressions'
    return target


def git(*args):
    return subprocess.check_output(['git', *args])


def prepare():
    commit = os.environ['SAPORE_PUBLIC_COMMIT']
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('invalid deployment commit')
    if git('rev-parse', 'HEAD').decode().strip() != commit:
        raise ValueError('checkout does not match deployment')
    after = json.loads(Path(FEED).read_bytes())
    # Technical/signal commits do not end a release. Retain the latest
    # semantic feed delta along the deployed commit's first-parent ancestry.
    # The checkout includes at most 32 ancestors; an incomplete search must
    # fail closed instead of silently reducing coverage to one canary.
    cursor = commit
    for _ in range(32):
        parent = git('rev-parse', '--verify', cursor + '^').decode().strip()
        before = json.loads(git('show', parent + ':' + FEED))
        target = make_target(before, after)
        if target['recipes'] or target['absent_ids']:
            break
        cursor = parent
    else:
        raise ValueError('release delta unavailable within bounded ancestry')
    target['scope'] = 'release-delta'
    target['release_commit'] = cursor
    target['release_parent'] = parent
    target = add_regression_targets(target, after)
    target.update(public_commit=commit, pages_run_id=os.environ.get('SAPORE_PAGES_RUN_ID'),
                  qa_repository=os.environ.get('GITHUB_REPOSITORY'),
                  qa_run_id=os.environ.get('GITHUB_RUN_ID'))
    target['asset_sha256'] = {
        name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
        for name in [FEED, 'app/data/approved-r4-1.json', 'app/index.html', 'app/layout-r3.js', 'app/layout-r3.css', 'app/category-index.js', 'app/category-index.css', 'app/data/recovered-photos.js']
    }
    Path('config').mkdir(exist_ok=True)
    Path('config/publication-qa-target.json').write_text(json.dumps(target, ensure_ascii=False))
    return target


if __name__ == '__main__':
    print(json.dumps(prepare(), ensure_ascii=False))
