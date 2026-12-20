"""Read-only browser QA for the public Sapore GitHub Pages site.

No GitHub writes, private recipe reads, release approvals, or synthetic
publication. Any unavailable check fails closed.
"""
import json
import hashlib
import pathlib
import sys
import traceback
from urllib.parse import quote
from playwright.sync_api import sync_playwright
from sapore_recipe_display_checks import assert_recipe_display, assert_preserve_notice

URL = "https://enricobertotti-rgb.github.io/Ricettario-personale/app/"
OUT = pathlib.Path("qa-artifacts")
OUT.mkdir(exist_ok=True)
report = {"url": URL, "modes": {}, "ok": False}
target_path = pathlib.Path("config/publication-qa-target.json")
TARGET = json.loads(target_path.read_text()) if target_path.exists() else None
if not TARGET or not TARGET.get('public_commit'):
    raise RuntimeError('Missing public deployment target')
report['provenance'] = {key: TARGET.get(key) for key in (
    'public_commit', 'pages_run_id', 'qa_repository', 'qa_run_id', 'scope', 'asset_sha256')}
report['target_ids'] = [row['source_id'] for row in TARGET['recipes']]
report['absent_ids'] = TARGET['absent_ids']


def check(value, name):
    if not value:
        raise AssertionError(name)


def require_complete_catalog(page):
    page.wait_for_function("window.__saporeCatalogReady !== undefined", timeout=20000)
    state = page.evaluate("window.__saporeCatalogReady")
    check(state["status"] == "loaded", "incomplete catalog: " + state["status"])


def check_cold_recipe_links(browser, record, label, width, height, mobile):
    """A new incognito context per URL proves the initial asynchronous load.

    Navigating hashes in the already-loaded QA page cannot catch a lost pending
    deep link. Use public release targets; never seed the catalog in this page.
    """
    record["cold_recipe_links"] = []
    for target in (TARGET.get("recipes", [TARGET]) if TARGET else []):
        source_id = target["source_id"]
        encoded = quote(source_id, safe="")
        if encoded == source_id:
            continue
        for form, value in (("raw", source_id), ("encoded", encoded)):
            entry = {"id": source_id, "form": form, "ok": False}
            record["cold_recipe_links"].append(entry)
            cold_context = browser.new_context(
                viewport={"width": width, "height": height}, is_mobile=mobile,
                has_touch=mobile, device_scale_factor=2 if mobile else 1,
            )
            cold_page = cold_context.new_page()
            errors = []
            cold_page.on("pageerror", lambda error: errors.append(str(error)))
            try:
                response = cold_page.goto(URL + "#recipe=" + value,
                                          wait_until="domcontentloaded", timeout=60000)
                check(response is not None and response.status == 200, "cold deep link HTTP failure")
                require_complete_catalog(cold_page)
                cold_page.wait_for_function(
                    "title => document.getElementById('recipeTitle')?.textContent === title",
                    arg=target["title"], timeout=20000,
                )
                actual = cold_page.evaluate("id => RECIPES.filter(r => r.id === id)", source_id)
                check(len(actual) == 1, "cold deep link missing or duplicated ID")
                recipe = actual[0]
                check(recipe["reviewedRecordSha256"] == target["reviewed_digest"], "cold deep link digest mismatch")
                check(recipe["ingredients"] == target["ingredients"] and recipe["steps"] == target["steps"],
                      "cold deep link culinary content mismatch")
                check(cold_page.locator(".step").count() == len(target["steps"]), "cold deep link steps missing")
                check(cold_page.locator("#ingredientTitle").is_visible(), "cold deep link ingredients missing")
                check(not errors, "cold deep link JS errors: " + repr(errors[:3]))
                if mobile:
                    check(cold_page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 2,
                          "cold deep link mobile overflow")
                entry.update(ok=True, digest=target["reviewed_digest"], http=response.status)
            except Exception as exc:
                entry["error"] = str(exc)
                try:
                    cold_page.screenshot(path=str(OUT / (label + "-cold-" + str(len(record["cold_recipe_links"])) + ".png")),
                                         full_page=True, timeout=10000)
                except Exception:
                    pass
                raise
            finally:
                cold_context.close()


def run_mode(browser, label, width, height, mobile=False):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1,
    )
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    record = {"http": None, "categories": None, "curry_results": None,
              "steps": None, "print_handler": False, "pantry": False,
              "deep_link": False, "search_navigation": False}
    report["modes"][label] = record
    try:
        for path, expected in TARGET['asset_sha256'].items():
            asset_url = URL + path.removeprefix('app/')
            asset = context.request.get(asset_url, timeout=60000)
            check(asset.status == 200, 'public asset unavailable: ' + path)
            check(hashlib.sha256(asset.body()).hexdigest() == expected,
                  'live deployment differs from target: ' + path)
        record['deployment_assets_match'] = True
        response = page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        check(response is not None, "missing HTTP response")
        record["http"] = response.status
        check(response.status == 200, "HTTP status not 200")
        page.wait_for_selector("#indexToggle", timeout=20000)
        require_complete_catalog(page)
        check("Sapore" in page.title(), "wrong document title")

        # Audit every loaded recipe, not only the release canary and screenshots.
        record["ingredient_layout"] = page.evaluate(r"""(function(){
 const report={loaded:RECIPES.length,visible:saporeVisibleRecipes().length,ingredients:0,sections:0,errors:[]};
 const required={
  "GZ-00022":["per 4 chupitos","per 16 fagottini"],
  "GZ-00076":["riso","ripieno","pastella e frittura","finitura"],
  "GZ-00078":["spaghetti","ragù"],
  "GZ-03980":["ragù bianco"],
  "SRC-cee57022ae788f69":["ripieno e copertura"],
  "SRC-e0d82ce4287f95d7":["base","impasto cacao","impasto chiaro"],
  "SRC-HIST-f51bde659a5f4c3b":["impasto","farcitura"]
 };
 const ids=new Set(),errors=report.errors;
 const add=(id,kind,text)=>{if(errors.length<80)errors.push({id,kind,text:String(text).slice(0,150)});};
 for(const recipe of RECIPES){
  if(ids.has(recipe.id)){add(recipe.id,"duplicate_id","duplicate catalog ID");continue;}
  ids.add(recipe.id);
  const root=document.createElement("template");
  root.innerHTML=ingredientRows(recipe.ingredients);
  let currentHeading="",awaitingIngredient=false,headings=[];
  for(const child of root.content.children){
   if(child.classList.contains("ingSection")){
    const section=(child.textContent||"").trim().toLocaleLowerCase("it");
    report.sections++;
    if(awaitingIngredient)add(recipe.id,"empty_group",section);
    if(section===currentHeading)add(recipe.id,"repeated_group",section);
    if(section==="ingredienti"||section==="pasta fillo")add(recipe.id,"wrong_group",section);
    currentHeading=section;awaitingIngredient=true;headings.push(section);
   }else if(child.classList.contains("ing")){
    report.ingredients++;awaitingIngredient=false;
    const text=(child.textContent||"").trim();
    if(/^(?:pastella e frittura|ripieno e copertura|impasto cacao|impasto chiaro|ragù bianco|condimento verdure)\s*:/i.test(text))
      add(recipe.id,"section_as_ingredient",text);
    if(/q\.\s*b\.?|quanto basta/i.test(text)&&!child.querySelector(".ingQuantity"))
      add(recipe.id,"uncolored_qb",text);
   }
  }
  if(awaitingIngredient)add(recipe.id,"trailing_group",currentHeading);
  if(required[recipe.id]){
   for(const label of required[recipe.id])if(!headings.includes(label))add(recipe.id,"missing_group",label);
   if(recipe.id==="GZ-00022"&&!root.content.textContent.toLocaleLowerCase("it").includes("pasta fillo"))
    add(recipe.id,"lost_ingredient","Pasta fillo");
  }
 }
 report.inspected_ids=ids.size;
 return report;
})()""")
        check(record["ingredient_layout"]["loaded"] == record["ingredient_layout"]["inspected_ids"],
              "duplicate recipe identities in ingredient audit")
        check(not record["ingredient_layout"]["errors"],
              "ingredient layout regressions: " + str(record["ingredient_layout"]["errors"][:8]))
        (OUT / (label + "-ingredient-layout.json")).write_text(
            json.dumps(record["ingredient_layout"], ensure_ascii=False, indent=2), encoding="utf-8"
        )

        page.locator("#indexToggle").click()
        page.wait_for_selector("#indexCategories .categoryCard", timeout=20000)
        record["categories"] = page.locator("#indexCategories [data-macro]").count()
        check(record["categories"] == 10, "wrong macrocategory count")
        page.locator('[data-macro="primi"]').click()
        for sub in ('Pasta', 'Gnocchi', 'Riso e risotti', 'Couscous e altri cereali', 'Zuppe e minestre'):
            check(page.locator(f'#indexCategories [data-sub="{sub}"]').is_visible(), 'missing first-course group ' + sub)
        check(page.locator('#searchResults [data-openid]').count() == 0, 'expected subcategory index')
        page.locator('[data-sub="Riso e risotti"]').click()
        check(page.locator('#searchResults button[data-openid]').count() > 0, 'rice group empty')
        page.locator('#indexToggle').click()
        page.locator('[data-country-index="open"]').click()
        country_cards = page.locator('[data-country]')
        check(country_cards.count() > 0, 'country index empty')
        country_total = country_cards.evaluate_all('(ns)=>ns.reduce((s,n)=>s+parseInt(n.querySelector("small").textContent),0)')
        check(country_total == page.evaluate('saporeVisibleRecipes().length'), 'country totals do not match unique recipes')
        country_cards.first.click()
        country_ids = page.locator('#searchResults [data-openid]').evaluate_all('(ns)=>ns.map(n=>n.dataset.openid)')
        expected_ids = page.evaluate('saporeVisibleRecipes().filter(saporeCountryMatches).map(r=>r.id)')
        check(set(country_ids) == set(expected_ids) and len(country_ids) == len(set(country_ids)), 'country membership or duplicates')
        page.locator('#searchResults [data-openid]').first.click()
        check(page.evaluate('selected.id') == country_ids[0], 'country link changed recipe identity')
        page.locator('#categoryToggle').click()
        check(page.locator('#searchResults [data-openid]').count() == len(country_ids), 'return lost country')
        page.locator('#indexToggle').click()
        record['country_index_links_ok'] = True
        record['macro_subcategory_country_ok'] = True

        page.locator("#search").fill("curry")
        page.wait_for_timeout(350)
        results = page.locator("#searchResults button[data-openid]")
        record["curry_results"] = results.count()
        check(record["curry_results"] > 0, "curry search has zero results")
        result_ids = results.evaluate_all("(nodes)=>nodes.map(n=>n.dataset.openid)")
        check("GZ-03841" in result_ids, "curry title search omits Curry verde Thai")
        record["title_search_regression"] = True
        chosen_id = result_ids[0]
        results.first.click()
        page.wait_for_selector("#printRecipe", timeout=20000)
        record["steps"] = page.locator(".step").count()
        check(record["steps"] > 0, "recipe steps not rendered")
        amounts = page.locator(".r3Ingredients .ingQuantity")
        check(amounts.count() > 0, "quantities are not marked up in the rendered recipe")
        record["quantity_colors"] = amounts.first.evaluate(
            "(el) => ({amount: getComputedStyle(el).color, ingredient: getComputedStyle(el.closest('.ing')).color})"
        )
        check(record["quantity_colors"]["amount"] != record["quantity_colors"]["ingredient"],
              "ingredient quantity is not visually distinguished by color")

        # Navigation from search must remain inside the search result set.
        # Known historical bug: it navigates full category instead.
        next_button = page.locator("#nextRecipe")
        previous_button = page.locator("#previousRecipe")
        next_label = next_button.get_attribute("aria-label") or ""
        prev_label = previous_button.get_attribute("aria-label") or ""
        if record["curry_results"] == 1:
            record["search_navigation"] = next_button.is_disabled() and previous_button.is_disabled()
        else:
            # A source search must not expose a category-sized counter.
            position = page.locator(".recipePosition").inner_text()
            record["search_navigation"] = position.endswith("/ " + str(record["curry_results"]))
        if not record["search_navigation"]:
            record["navigation_issue"] = "SEARCH_NAVIGATION_OUTSIDE_RESULT_SET"

        if record["curry_results"] > 1:
            page.locator("#nextRecipe").click()
            record["search_next_ok"] = (
                page.locator(".recipePosition").inner_text()
                == "2 / " + str(record["curry_results"])
            )
            check(record["search_next_ok"], "NEXT_RECIPE_OUTSIDE_SEARCH_RESULTS")
            check(page.evaluate("selected && selected.id") in result_ids, "next recipe escaped search results")
            page.locator("#previousRecipe").click()
            check(page.evaluate("selected && selected.id") == chosen_id, "previous recipe did not restore search result")

        page.evaluate("window.__saporePrintCalled=false;window.print=()=>{window.__saporePrintCalled=true}")
        page.locator("#printRecipe").click()
        record["print_handler"] = page.evaluate("window.__saporePrintCalled === true")
        check(record["print_handler"], "print handler not called")
        if label == "desktop":
            pdf = page.pdf(format="A4", print_background=True)
            check(len(pdf) > 3000, "print PDF empty")
            (OUT / "desktop-print.pdf").write_bytes(pdf)

        page.goto(URL + "#recipe=" + chosen_id, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#printRecipe", timeout=20000)
        record["deep_link"] = page.locator(".step").count() > 0
        check(record["deep_link"], "direct recipe deep link missing")

        page.locator("#pantryToggle").click()
        page.wait_for_selector("#ingredientInput", timeout=10000)
        page.locator("#ingredientInput").fill("farina")
        page.wait_for_timeout(350)
        record["pantry"] = page.locator("#pantryResults").count() == 1
        check(record["pantry"], "pantry results panel absent")
        for target in (TARGET.get("recipes", [TARGET]) if TARGET else []):
            page.goto(URL + "#recipe=" + target["source_id"], wait_until="domcontentloaded", timeout=60000)
            require_complete_catalog(page)
            page.wait_for_selector("#recipeTitle", timeout=20000)
            check(page.locator("#recipeTitle").inner_text() == target["title"], "published recipe title missing: " + target["source_id"])
            if quote(target["source_id"], safe="") != target["source_id"]:
                page.goto(URL + "#recipe=" + quote(target["source_id"], safe=""), wait_until="domcontentloaded", timeout=60000)
                require_complete_catalog(page)
                page.wait_for_selector("#recipeTitle", timeout=20000)
                check(page.locator("#recipeTitle").inner_text() == target["title"], "encoded recipe deep link missing")
            actual = page.evaluate("id=>RECIPES.filter(r=>r.id===id)", target["source_id"])
            check(len(actual) == 1, "published recipe missing or duplicated")
            recipe = actual[0]
            check(recipe["reviewedRecordSha256"] == target["reviewed_digest"], "published digest mismatch")
            check(recipe["ingredients"] == target["ingredients"] and recipe["steps"] == target["steps"], "published culinary content differs")
            check(page.locator(".step").count() == len(target["steps"]), "published steps not rendered")
            check(page.locator("#ingredientTitle").is_visible(), "published ingredients not visible")
            screen_fields = assert_recipe_display(page, recipe, target['display_fields'])
            page.emulate_media(media="print")
            print_fields = assert_recipe_display(page, recipe, target['display_fields'])
            page.emulate_media(media="screen")
            record.setdefault("recipe_display", []).append({"id": target["source_id"],
                "screen": screen_fields, "print": print_fields, "ok": True})
            check(recipe.get("photo") is None, "unexpected published image")
            result = {"id":target["source_id"], "digest":target["reviewed_digest"], "ok":True}
            record.setdefault("published_recipes", []).append(result)
            record["published_recipe"] = result
        record['public_safety_hold'] = assert_preserve_notice(page, URL)
        record['apricot_hold'] = assert_preserve_notice(page, URL, 'GZ-03623', 'Confettura di albicocche')
        check_cold_recipe_links(browser, record, label, width, height, mobile)
        if TARGET and TARGET.get("absent_ids"):
            check(page.evaluate("ids=>ids.every(id=>!RECIPES.some(r=>r.id===id))", TARGET["absent_ids"]), "quarantined recipe remains in live catalog")
        if mobile:
            overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            record["overflow_px"] = overflow
            check(overflow <= 2, "mobile horizontal overflow")
        check(not errors, "uncaught JS exceptions: " + repr(errors[:3]))
        check(record["search_navigation"], "SEARCH_NAVIGATION_OUTSIDE_RESULT_SET")
        record["ok"] = True
    except Exception as exc:
        record["ok"] = False
        record["error"] = str(exc)
        record["trace"] = traceback.format_exc()[-2000:]
        raise
    finally:
        try:
            page.screenshot(path=str(OUT / (label + ".png")), full_page=True, timeout=10000)
        except Exception as exc:
            record["screenshot_error"] = str(exc)
        context.close()


def main():
    failures = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True, args=["--no-sandbox"])
        for label, width, height, mobile in [
            ("desktop", 1440, 900, False),
            ("mobile", 390, 844, True),
        ]:
            try:
                run_mode(browser, label, width, height, mobile)
            except Exception as exc:
                failures.append(label + ": " + str(exc))
        browser.close()
    report["ok"] = not failures
    report["failures"] = failures
    (OUT / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

