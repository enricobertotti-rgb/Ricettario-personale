"""Read-only assertions for approved optional fields in the rendered recipe."""

NOTE_FIELDS = ('notes', 'safety_notes', 'variants')
DISPLAY_FIELDS = NOTE_FIELDS + ('prep', 'cook', 'rest', 'originalTimes')


def text_parts(value):
    if value is None:
        return []
    values = value if isinstance(value, list) else [value]
    if any(not isinstance(item, str) for item in values):
        raise AssertionError('unsupported recipe text field type')
    return [item for item in values if item.strip()]


def assert_recipe_display(page, recipe, expected=None, scope='.r3Recipe'):
    """Check real DOM text and visibility, not just data presence or digest."""
    if expected is not None:
        for field in DISPLAY_FIELDS:
            assert recipe.get(field) == expected.get(field), 'loaded field differs: ' + field
    card = page.locator(scope)
    result = {}
    for field in NOTE_FIELDS:
        wanted = text_parts(recipe.get(field))
        section = card.locator('[data-recipe-field="' + field + '"]')
        assert section.count() == int(bool(wanted)), 'missing or unexpected section: ' + field
        if wanted:
            assert section.is_visible(), 'hidden section: ' + field
            assert section.locator('p').all_text_contents() == wanted, 'text differs: ' + field
        result[field] = len(wanted)
    original = recipe.get('originalTimes')
    structured = original if isinstance(original, dict) else {}
    for field in ('prep', 'cook', 'rest', 'total'):
        value = structured.get(field) if field == 'total' else recipe.get(field)
        if not isinstance(value, str) or not value.strip():
            value = structured.get(field)
        wanted = value if isinstance(value, str) and value.strip() else None
        metric = card.locator('[data-recipe-field="' + field + '"] dd')
        assert metric.count() == int(wanted is not None), 'missing or unexpected time: ' + field
        if wanted is not None:
            assert metric.is_visible() and metric.text_content() == wanted, 'time differs: ' + field
    original_text = original if isinstance(original, str) and original.strip() else None
    fallback = card.locator('[data-recipe-field="originalTimes"] dd')
    assert fallback.count() == int(original_text is not None), 'missing or unexpected original time text'
    if original_text is not None:
        assert fallback.is_visible() and fallback.text_content() == original_text, 'original time text differs'
    return result


def assert_preserve_notice(page, url):
    """Cold deep link, search and print must show only the safety notice."""
    recipe_id = 'GZ-03640'
    page.goto('about:blank')
    page.goto(url + '#recipe=' + recipe_id)
    page.wait_for_function("window.__saporePublicationImport?.status === 'loaded'")
    assert page.locator('#recipeTitle').inner_text() == 'Conserva di pomodorini'
    for media in ('screen', 'print'):
        page.emulate_media(media=media)
        assert page.locator('#safetyHoldTitle').is_visible()
        assert 'temperatura ambiente' in page.locator('.r3Recipe').inner_text()
        assert page.locator('.r3Recipe .step, .r3Recipe .ing, #preparationRows').count() == 0
    page.emulate_media(media='screen')
    assert page.evaluate("""id => {
        const card=SAPORE_ORIGINAL_RECORDS.get(id), live=RECIPES.find(r=>r.id===id);
        return [card,live].every(r=>r?.publicSafetyHold===true &&
            Object.keys(r).every(k=>['id','name','category','source','ingredients','steps','publicSafetyHold'].includes(k)) &&
            !r.ingredients.length && !r.steps.length) && !pantryIndex().some(r=>r.id===id);
    }""", recipe_id)
    for feed in ('data/approved-r4-1.json', 'data/published-r15.json'):
        response = page.request.get(url + feed)
        assert response.ok
        assert all(r.get('id') != recipe_id and r.get('aliasOf') != recipe_id
                   for r in response.json()['recipes']), 'protected identity found in ' + feed
    page.locator('#indexToggle').click()
    page.locator('#search').fill('Conserva di pomodorini')
    page.locator(f'[data-openid="{recipe_id}"]').click()
    assert page.locator('#safetyHoldTitle').is_visible()
    return {'id': recipe_id, 'screen': True, 'print': True, 'search': True, 'pantry_excluded': True}
