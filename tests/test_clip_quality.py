import pytest

from clip_quality import assess_clip, assess_clips


def _words(items):
    return [{"w": word, "s": start, "e": end} for word, start, end in items]


def test_valid_clip_gets_a_separate_editorial_score():
    words = _words([
        ("The", 0.2, 0.4), ("answer", 0.5, 0.9), ("is", 1.0, 1.1),
        ("actually", 1.2, 1.6), ("much", 1.7, 1.9), ("simpler.", 2.0, 2.5),
        ("Here", 10.0, 10.3), ("is", 10.4, 10.5), ("why.", 10.6, 11.0),
    ])
    clip = {"start": 0, "end": 30, "predicted_score": 91}
    result = assess_clip(clip, words, 60)
    assert result["eligible"] is True
    assert result["score"] is not None
    assert result["grade"] in {"strong", "acceptable", "review"}
    assert result["metrics"]["word_count"] == 9
    assert clip["predicted_score"] == 91


def test_small_timestamp_drift_is_clamped_to_source():
    result = assess_clip({"start": -0.2, "end": 30.2}, [], 30)
    assert result["eligible"] is True
    assert result["normalized_start"] == 0.0
    assert result["normalized_end"] == 30.0
    assert "boundary_adjusted" in result["flags"]
    assert result["score"] is None


@pytest.mark.parametrize("clip", [
    {"start": -4, "end": 25}, {"start": 70, "end": 90},
    {"start": 20, "end": 10}, {"start": float("nan"), "end": 30},
])
def test_invalid_or_out_of_source_timestamps_are_rejected(clip):
    result = assess_clip(clip, [], 60)
    assert result["eligible"] is False
    assert result["grade"] == "rejected"
    assert result["rejection_reasons"]


def test_duration_outside_requested_band_is_rejected():
    result = assess_clip({"start": 0, "end": 10}, [], 60, 20, 45)
    assert result["eligible"] is False
    assert "duration_out_of_range" in result["rejection_reasons"]


def test_context_and_silence_signals_are_exposed_as_review_flags():
    words = _words([
        ("Because", 4.0, 4.4), ("we", 4.5, 4.6), ("tested", 4.7, 5.1),
        ("the", 5.2, 5.3), ("system", 5.4, 5.8), ("and", 29.0, 29.3),
    ])
    result = assess_clip({"start": 0, "end": 30}, words, 60)
    assert result["eligible"] is True
    assert "long_lead_silence" in result["flags"]
    assert "context_dependent_opening" in result["flags"]
    assert "unfinished_ending" in result["flags"]
    assert result["score"] < 100
    assert result["messages"]


def test_empty_transcript_is_unrated_not_rejected():
    result = assess_clip({"start": 0, "end": 30}, [], 60)
    assert result["eligible"] is True
    assert result["score"] is None
    assert result["grade"] == "unrated"


def test_assess_clips_preserves_order_and_reports_rejections():
    clips = [
        {"start": 0, "end": 30, "predicted_score": 90},
        {"start": -10, "end": 20, "predicted_score": 80},
        {"start": 60, "end": 90, "predicted_score": 70},
    ]
    accepted, rejected = assess_clips(clips, [], 90)
    assert len(accepted) == 2 and len(rejected) == 1
    assert [c["predicted_score"] for c in accepted] == [90, 70]
    assert accepted[0]["editorial_qc"]["grade"] == "unrated"
    assert rejected[0]["index"] == 1


def test_word_timestamp_aliases_are_supported():
    words = [{"word": "Bonjour", "start": 1.0, "end": 1.4}]
    result = assess_clip({"start": 0, "end": 30}, words, 30)
    assert result["metrics"]["word_count"] == 1
