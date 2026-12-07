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
