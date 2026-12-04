"""Fast unit tests (no models or network needed)."""
from app.agent import parse_reply, retrieval_query
from app.ingest import chunk_text
from app.retrieval import reciprocal_rank_fusion, tokenize


def test_chunks_respect_size_and_overlap():
    text = " ".join(f"Sentence number {i} talks about warranty terms." for i in range(60))
    chunks = chunk_text(text, size=200, overlap=40)
    assert len(chunks) > 5
    assert all(len(c) <= 200 + 40 for c in chunks)
    # overlap: the start of each chunk repeats the end of the previous one
    assert chunks[1][:20] in chunks[0]


def test_long_sentence_is_hard_split():
    assert all(len(c) <= 100 for c in chunk_text("x" * 450, size=100, overlap=0))


def test_empty_text_gives_no_chunks():
    assert chunk_text("   \n  ") == []


def test_rrf_rewards_agreement_between_rankers():
    fused = reciprocal_rank_fusion([[1, 2, 3], [3, 1, 4]])
    ranked = sorted(fused, key=fused.get, reverse=True)
    assert ranked[0] == 1 and ranked[1] == 3 and 4 in fused


def test_tokenize():
    assert tokenize("Refund within 30-days!") == ["refund", "within", "30", "days"]


def test_parse_reply_json_inside_text():
    raw = 'Sure:\n{"answer": "Yes [1]", "citations": [1], "action": "none", "suggestions": ["More?"]}\nThanks'
    out = parse_reply(raw)
    assert out["answer"] == "Yes [1]" and out["citations"] == [1]


PAST = [{"role": "user", "content": "I need 60 CoolBreeze ACs for my hotel"}, {"role": "assistant", "content": "..."}]


def test_page_context_overrides_earlier_topic():
    q = retrieval_query("Tell me about this product", PAST, "BrewMate Kettle (1.7L, ₹1,499)")
    assert "BrewMate" in q and "CoolBreeze" not in q


def test_short_follow_up_uses_previous_turn():
    assert "CoolBreeze" in retrieval_query("and the warranty?", PAST, None)


def test_full_new_question_is_not_polluted_by_history():
    q = retrieval_query("What is the price of the AquaWave 7kg top load machine?", PAST, None)
    assert "CoolBreeze" not in q


def test_parse_reply_falls_back_to_text():
    assert parse_reply("plain answer")["answer"] == "plain answer"


def test_escalation_intent_detection():
    from app.agent import WANTS_HUMAN
    assert WANTS_HUMAN.search("Can I talk to a human?")
    assert WANTS_HUMAN.search("yes please")
    assert not WANTS_HUMAN.search("Tell me about the MixPro: features, warranty and delivery time.")
