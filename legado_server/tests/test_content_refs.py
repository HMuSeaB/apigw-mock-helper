from services.content_refs import InvalidContentRef, issue_content_ref, resolve_content_ref


def test_content_ref_round_trip():
    ref = issue_content_ref("book", "fixture", "book-ref", "chapter-1")
    data = resolve_content_ref(ref)
    assert data["source_id"] == "fixture"
    assert data["chapter_ref"] == "chapter-1"


def test_content_ref_rejects_external_url():
    try:
        resolve_content_ref("https://example.invalid/chapter")
    except InvalidContentRef:
        pass
    else:
        raise AssertionError("external URL must be rejected")


def test_content_ref_rejects_tampering():
    ref = issue_content_ref("book", "fixture", "book-ref", "chapter-1")
    tampered = ref[:-1] + ("A" if ref[-1] != "A" else "B")
    try:
        resolve_content_ref(tampered)
    except InvalidContentRef:
        pass
    else:
        raise AssertionError("tampered reference must be rejected")
