"""Regression: separated notes and original times survive screen and print."""
import functools
import http.server
import json
import os
from pathlib import Path
import sys
import threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sapore_recipe_display_checks import assert_recipe_display, assert_preserve_notice

OUT = Path(os.environ.get('SAPORE_DISPLAY_TEST_OUT', '/tmp/sapore-display-qa'))
OUT.mkdir(parents=True, exist_ok=True)
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{server.server_port}/app/'
rid = 'SAP-GZ-EN-SAVORY_OLIVE_MADELEINES'
expected = next(row for row in json.loads((ROOT / 'app/data/published-r15.json').read_text())['recipes'] if row['id'] == rid)
report = []
try:
    with sync_playwright() as pw:
        launch = {'executable_path': os.environ['SAPORE_BROWSER_EXECUTABLE']} if os.environ.get('SAPORE_BROWSER_EXECUTABLE') else {'channel': 'chrome'}
        browser = pw.chromium.launch(**launch, headless=True, args=['--no-sandbox'])
        for width, height in ((1440, 900), (390, 844), (768, 1024)):
            page = browser.new_page(viewport={'width': width, 'height': height})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            old_layout = os.environ.get('SAPORE_TEST_LAYOUT_FILE')
            if old_layout:
                page.route('**/layout-r3.js*', lambda route: route.fulfill(path=old_layout, content_type='text/javascript'))
            page.goto(url + '#recipe=' + rid)
            page.wait_for_function("window.__saporePublicationImport?.status === 'loaded'")
            page.wait_for_selector('#recipeTitle')
            snapshot = page.evaluate('JSON.stringify(RECIPES)')
            actual = page.evaluate('id => RECIPES.find(r => r.id === id)', rid)
            assert actual['ingredients'] == expected['ingredients'] and actual['steps'] == expected['steps']
            screen = assert_recipe_display(page, actual, expected)
            assert page.locator('.step').count() == 12
            assert page.evaluate('document.documentElement.scrollWidth - innerWidth') <= 2
            page.screenshot(path=str(OUT / f'madeleines-{width}.png'), full_page=True)
            page.emulate_media(media='print')
            printed = assert_recipe_display(page, actual, expected)
            pdf = page.pdf(format='A4', print_background=True)
            (OUT / f'madeleines-{width}.pdf').write_bytes(pdf)
            assert len(pdf) > 3000
            page.emulate_media(media='screen')
            # Synthetic display-only inputs never enter RECIPES or a saved feed.
            fixtures = [
                {'steps': ['Mescolare.'], 'notes': ['Prima nota.', 'Seconda nota.'],
                 'safety_notes': ['Conservazione dichiarata.', 'Allergeni dichiarati.'],
                 'variants': ['Variante A.', 'Variante B.'],
                 'originalTimes': {'prep': '8 min', 'cook': '20 min', 'rest': 'almeno 1 ora',
                                   'total': 'Riferimento parziale: almeno 1 ora e 28 min; totale esatto non calcolabile.'}},
                {'steps': ['Mescolare.'], 'notes': 'Nota precedente.', 'prep': '10 min',
                 'originalTimes': {'prep': '8 min', 'cook': '20 min', 'total': ' '}, 'variants': []},
                {'steps': ['Mescolare.'], 'notes': [], 'safety_notes': ' ', 'variants': None},
                {'steps': ['Mescolare.'], 'notes': '<img src=x onerror=alert(1)>',
                 'safety_notes': '<script>alert(1)</script>', 'variants': ['<b>Testo letterale</b>'],
                 'originalTimes': '<em>Non HTML</em>'},
            ]
            for fixture in fixtures:
                before = json.dumps(fixture, sort_keys=True)
                page.evaluate("r => { const old=document.getElementById('displayFixture'); if(old)old.remove(); const node=document.createElement('article'); node.id='displayFixture'; node.className='r3Recipe'; node.innerHTML=recipeMetrics(r)+recipeMethod(r); document.getElementById('app').appendChild(node); }", fixture)
                assert_recipe_display(page, fixture, scope='#displayFixture')
                assert page.locator('#displayFixture script, #displayFixture img, #displayFixture b, #displayFixture em').count() == 0
                assert json.dumps(fixture, sort_keys=True) == before
            # Exercise the exact real regression on screen and print, at every viewport.
            pinza_id = 'SRC-5cae725092afd0bc'
            pinza_expected = next(row for row in json.loads((ROOT / 'app/data/published-r15.json').read_text())['recipes'] if row['id'] == pinza_id)
            assert isinstance(pinza_expected['originalTimes']['total'], str) and pinza_expected['originalTimes']['total'].strip()
            page.locator('#displayFixture').evaluate('(node) => node.remove()')
            page.goto(url + '#recipe=' + pinza_id)
            page.wait_for_function("window.__saporePublicationImport?.status === 'loaded'")
            page.wait_for_selector('.r3Recipe [data-recipe-field="total"] dd')
            pinza_actual = page.evaluate('id => RECIPES.find(r => r.id === id)', pinza_id)
            assert_recipe_display(page, pinza_actual, pinza_expected)
            page.emulate_media(media='print')
            assert_recipe_display(page, pinza_actual, pinza_expected)
            page.emulate_media(media='screen')
            assert page.evaluate('JSON.stringify(RECIPES)') == snapshot
            notice = assert_preserve_notice(page, url)
            apricot = assert_preserve_notice(page, url, 'GZ-03623', 'Confettura di albicocche')
            assert not errors, errors
            report.append({'viewport': [width, height], 'screen': screen, 'print': printed,
                           'safety_hold': notice, 'apricot_hold': apricot, 'fixture_groups': len(fixtures), 'recipes_unchanged': True, 'ok': True})
            page.close()
        browser.close()
finally:
    server.shutdown()
    (OUT / 'display-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
