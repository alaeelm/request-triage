"""Knowledge base parsing, audience filter and hybrid retrieval."""


def test_kb_files_and_audiences(kb):
    aud = {f.name: f.audience for f in kb.files}
    assert aud["faq-members.md"] == "affiliated"
    assert aud["faq-non-members.md"] == "non-affiliated"
    assert aud["faq-general.md"] == "both"
    assert all(len(f.sha256) == 64 for f in kb.files)


def test_passages_are_h2_sections(kb):
    ids = {p.id for p in kb.passages}
    assert "faq-members#how-do-i-get-my-membership-certificate" in ids
    p = kb.get("faq-members#how-do-i-get-my-membership-certificate")
    assert p.heading == "How do I get my membership certificate?"
    assert "5 CU" in p.text and p.audience == "affiliated"
    # table kept intact inside its section
    assert "| Individual Plus | 120 CU |" in kb.get("guide-fees-and-payments#membership-fees").text


def test_reply_style_is_not_a_factual_passage(kb):
    assert not any(p.file == "reply-style.md" for p in kb.passages)
    assert "under 150 words" in kb.style_rules


def test_group_filter(kb):
    aff = {p.file for p in kb.passages_for("affiliated")}
    non = {p.file for p in kb.passages_for("non-affiliated")}
    assert "faq-non-members.md" not in aff
    assert "faq-members.md" not in non and "guide-membership-services.md" not in non
    assert "faq-general.md" in aff and "faq-general.md" in non


def test_same_question_uses_group_content(retriever):
    q = "Membership certificate. How can I get a membership certificate?"
    aff = retriever.search(q, "affiliated")
    non = retriever.search(q, "non-affiliated")
    assert aff[0].passage.id == "faq-members#how-do-i-get-my-membership-certificate"
    assert non[0].passage.id == "faq-non-members#can-i-get-a-membership-certificate"
    assert all(h.passage.audience in ("affiliated", "both") for h in aff)
    assert all(h.passage.audience in ("non-affiliated", "both") for h in non)


def test_hits_carry_scores_and_are_deterministic(retriever):
    q = "Fee deadline. When exactly is my annual fee due?"
    a = retriever.search(q, "affiliated")
    b = retriever.search(q, "affiliated")
    assert [(h.passage.id, h.hybrid) for h in a] == [(h.passage.id, h.hybrid) for h in b]
    assert 0 < len(a) <= 4
    h = a[0]
    assert 0 <= h.bm25 <= 1 and 0 <= h.dense <= 1 and 0 <= h.hybrid <= 1
    assert h.hybrid == sorted([x.hybrid for x in a], reverse=True)[0]


def test_off_topic_query_finds_nothing(retriever):
    assert retriever.search("What is the best recipe for chocolate lava cake with raspberries?",
                            "affiliated") == []
