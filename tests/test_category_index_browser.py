"""Country index navigation, identity, search and responsive regression."""
import functools
import http.server
import json
import os
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
out = root / 'layout-qa-artifacts'
out.mkdir(exist_ok=True)
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root)))
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{server.server_port}/app/'
report = []
try:
 with sync_playwright() as p:
  launch = {'executable_path': os.environ['SAPORE_BROWSER_EXECUTABLE']} if os.environ.get('SAPORE_BROWSER_EXECUTABLE') else {'channel': 'chrome'}
  browser = p.chromium.launch(**launch, headless=True, args=['--no-sandbox'])
  for width, height in [(1440, 900), (390, 844), (768, 1024)]:
   page = browser.new_page(viewport={'width': width, 'height': height})
   errors = []
   page.on('pageerror', lambda e: errors.append(str(e)))
   page.goto(url)
   page.wait_for_function("window.__saporePublicationImport?.status === 'loaded'")
   assert page.locator('#indexCategories [data-macro]').count() == 10
   assert page.locator('#indexCategories [data-country-index="open"]').count() == 1
   snapshot = page.evaluate('JSON.stringify(RECIPES)')
   page.locator('[data-country-index="open"]').click()
   assert page.locator('.indexTop h2').inner_text() == 'Per paese'
   countries = page.locator('[data-country]').evaluate_all('(ns)=>ns.map(n=>({country:n.dataset.country,count:parseInt(n.querySelector("small").textContent)}))')
   assert countries
   assert sum(row['count'] for row in countries) == page.evaluate('saporeVisibleRecipes().length')
   page.screenshot(path=str(out / f'countries-{width}.png'), full_page=True)
   # Every country must expose its exact existing IDs, once each.
   for row in countries:
    page.locator('[data-country]').evaluate_all("(ns,c)=>ns.find(n=>n.dataset.country===c).click()",row['country'])
    ids = page.locator('#searchResults [data-openid]').evaluate_all('(ns)=>ns.map(n=>n.dataset.openid)')
    expected = page.evaluate('saporeVisibleRecipes().filter(saporeCountryMatches).map(r=>r.id)')
    assert len(ids) == len(set(ids)) == row['count']
    assert set(ids) == set(expected)
    page.locator('[data-country-index="open"]').click()
   country = next(row['country'] for row in countries if row['country']!='__unknown' and row['count']>1)
   page.locator('[data-country]').evaluate_all("(ns,c)=>ns.find(n=>n.dataset.country===c).click()",country)
   ids = page.locator('#searchResults [data-openid]').evaluate_all('(ns)=>ns.map(n=>n.dataset.openid)')
   page.screenshot(path=str(out / f'country-recipes-{width}.png'), full_page=True)
   page.locator('#searchResults [data-openid]').first.click()
   assert page.locator('#printRecipe').is_visible()
   assert page.locator('.recipePosition').inner_text().endswith('/ '+str(len(ids)))
   assert page.evaluate('selected.id') == ids[0]
   page.locator('#nextRecipe').click()
   assert page.evaluate('selected.id') == ids[1]
   page.locator('#previousRecipe').click()
   assert page.evaluate('selected.id') == ids[0]
   page.locator('#categoryToggle').click()
   assert page.locator('.indexTop h2').inner_text() == country
   title = page.locator('#searchResults strong').first.inner_text()
   page.locator('#search').fill(title)
   assert page.locator('#searchResults [data-openid]').count() > 0
   assert page.evaluate("[...document.querySelectorAll('#searchResults [data-openid]')].every(n=>saporeCountryMatches(RECIPES.find(r=>r.id===n.dataset.openid)))")
   page.locator('#clearSearch').click()
   group = page.evaluate('saporeGroup(saporeVisibleRecipes().find(saporeCountryMatches))[0]')
   page.locator('#countryCategoryFilter').select_option(group)
   assert page.evaluate("[...document.querySelectorAll('#searchResults [data-openid]')].every(n=>saporeScope(RECIPES.find(r=>r.id===n.dataset.openid)))")
   assert page.locator('#searchResults [data-openid]').count() > 0
   assert page.evaluate('document.documentElement.scrollWidth-innerWidth') <= 2
   page.locator('#indexToggle').click()
   assert page.locator('#indexCategories [data-macro]').count() == 10
   assert page.evaluate("!saporeCountry&&!saporeMacro&&!saporeCountryIndex")
   # Walk every real branch and reconcile the visible IDs, including flat groups.
   macro_cards = page.locator('#indexCategories [data-macro]').evaluate_all(
    '(ns)=>ns.map(n=>[n.dataset.macro,parseInt(n.querySelector("small").textContent)])')
   catalog_ids = set(page.evaluate('saporeVisibleRecipes().map(r=>r.id)'))
   assert sum(count for _, count in macro_cards) == len(catalog_ids)
   seen = set()
   recipes = page.locator('#searchResults [data-openid]')
   def displayed_ids():
    return recipes.evaluate_all('(ns)=>ns.map(n=>n.dataset.openid)')
   for macro, count in macro_cards:
    if not count:
     continue
    page.locator(f'#indexCategories [data-macro="{macro}"]').click()
    sub_cards = page.locator('#indexCategories [data-sub]')
    if sub_cards.count():
     assert recipes.count() == 0
     children = sub_cards.evaluate_all('(ns)=>ns.map(n=>[n.dataset.sub,parseInt(n.querySelector("small").textContent)])')
     assert sum(n for sub, n in children if sub != '*') == count
     if macro == 'primi':
      page.screenshot(path=str(out / f'primi-{width}.png'))
      assert page.locator('[data-sub="Gnocchi"]').is_visible()
      page.locator('#search').fill('risotto')
      assert recipes.count() and page.locator('#indexCategories').is_hidden()
      page.locator('#clearSearch').click()
      assert page.locator('[data-sub="Pasta"]').is_visible()
     partition = set()
     for sub, n in children:
      if sub == '*' or n == 0:
       continue
      page.locator(f'[data-sub="{sub}"]').click()
      ids = displayed_ids()
      assert len(ids) == len(set(ids)) == n
      assert not partition.intersection(ids)
      partition.update(ids)
      if macro == 'primi' and sub == 'Gnocchi':
       recipes.first.click()
       assert page.evaluate('selected.id') == ids[0]
       page.locator('#categoryToggle').click()
       assert displayed_ids() == ids
      page.locator('.indexTop [data-macro]').click()
     page.locator('[data-sub="*"]').click()
     assert set(displayed_ids()) == partition
    ids = displayed_ids()
    assert len(set(ids)) == len(ids) == count
    assert not seen.intersection(ids)
    seen.update(ids)
    page.locator('#indexToggle').click()
   assert seen == catalog_ids
   expected_groups = {
    'Moussaka greca con melanzane': ['unici',''],
    'Risi e bisi veneti': ['primi','Riso e risotti'],
    'Minestra di riso e patate': ['primi','Zuppe e minestre'],
    'Gnocchi alla romana': ['primi','Gnocchi'],
    'Fregola con baccalà': ['primi','Pasta'],
    'Scampi alla busara': ['secondi','Pesce, molluschi e crostacei'],
    'Frico friulano': ['secondi','Legumi, verdure e formaggi'],
    'Butter chicken indiano': ['secondi','Carne'],
    'Confettura di albicocche': ['basi','Confetture e conserve'],
    'Pasta fresca all': ['basi','Impasti e sfoglie'],
    'Sachertorte al cioccolato e confettura': ['dolci','Torte e biscotti'],
   }
   for prefix, expected in expected_groups.items():
    assert page.evaluate('name=>saporeGroup(saporeVisibleRecipes().find(r=>r.name.startsWith(name)))',prefix) == expected
   page.locator('[data-macro="primi"]').click()
   page.locator('[data-sub="Riso e risotti"]').click()
   assert recipes.count() > 1
   page.locator('#countryFilter').select_option('__unknown')
   assert page.evaluate("[...document.querySelectorAll('#searchResults [data-openid]')].every(n=>!saporeRecipeCountry(RECIPES.find(r=>r.id===n.dataset.openid)))")
   page.locator('#indexToggle').click()
   page.locator('#search').fill('curry')
   assert page.locator('#searchResults [data-openid]').count() > 0
   assert page.evaluate('JSON.stringify(RECIPES)') == snapshot
   assert not errors, errors
   report.append({'viewport':[width,height], 'ok':True, 'macro_count':10, 'countries':countries, 'recipes_unchanged':True,'country_identity_navigation_search':True})
   page.close()
  browser.close()
finally:
 server.shutdown()
 (out/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
print(json.dumps(report,indent=2,ensure_ascii=False))
