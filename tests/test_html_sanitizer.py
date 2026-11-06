from dashboard.services.html_sanitizer import sanitize_html


def test_keeps_allowed_markup():
    html = "<p>Hello <strong>world</strong></p><ul><li>One</li></ul>"

    cleaned = sanitize_html(html)

    assert "<p>" in cleaned
    assert "<strong>world</strong>" in cleaned
    assert "<li>One</li>" in cleaned


def test_removes_script_and_iframe():
    html = '<p>Safe</p><script>alert(1)</script><iframe src="https://x"></iframe>'

    cleaned = sanitize_html(html)

    assert "<script" not in cleaned
    assert "<iframe" not in cleaned
    assert "Safe" in cleaned


def test_removes_event_handlers_and_javascript_urls():
    html = '<p onclick="steal()">Click</p><a href="javascript:alert(1)">Go</a>'

    cleaned = sanitize_html(html)

    assert "onclick" not in cleaned
    assert "javascript:" not in cleaned


def test_keeps_safe_links():
    html = '<a href="https://example.com" title="Example">Link</a>'

    cleaned = sanitize_html(html)

    assert 'href="https://example.com"' in cleaned


def test_strips_html_comments():
    assert "<!-- hidden -->" not in sanitize_html("<p>Text</p><!-- hidden -->")
