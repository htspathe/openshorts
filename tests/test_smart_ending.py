import smart_ending


def _transcript(items):
    return {"segments": [{"words": [
        {"word": word, "start": start, "end": end}
        for word, start, end in items
    ]}]}


def test_extends_to_next_sentence_and_leaves_caption_breathing_room():
    transcript = _transcript([
        ("The answer", 28.0, 28.6),
        ("is", 28.7, 28.8),
        ("because", 29.0, 29.4),
        ("the", 30.0, 30.1),
        ("system", 30.1, 30.5),
        ("works.", 30.5, 31.0),
    ])
    plan = smart_ending.plan_smart_ending(
        {"start": 10, "end": 29.8}, transcript, 90, max_duration=60)
    assert plan["end"] >= 31.0
    assert plan["extension_seconds"] > 1.0
    assert plan["fade_out_seconds"] > 0
    assert plan["subtitle_safe"] is True
    assert plan["reason"] == "complete_sentence"


def test_finishes_a_word_that_would_otherwise_be_sliced():
    transcript = _transcript([
        ("This", 10.0, 10.2), ("is", 10.3, 10.4),
        ("unfinished", 10.5, 11.1),
    ])
    plan = smart_ending.plan_smart_ending(
        {"start": 0, "end": 10.8}, transcript, 30)
    assert plan["end"] >= 11.1
    assert plan["reason"] in {"complete_cut_word", "complete_sentence"}


def test_already_complete_sentence_gets_short_tail():
    transcript = _transcript([
        ("That", 10.0, 10.2), ("is", 10.2, 10.3), ("finished.", 10.4, 10.8),
    ])
    plan = smart_ending.plan_smart_ending(
        {"start": 0, "end": 10.9}, transcript, 30)
    assert plan["end"] > 10.9
    assert plan["reason"] == "breathing_room"
    assert plan["subtitle_safe"] is True


def test_does_not_pull_the_next_sentence_after_an_already_complete_ending():
    transcript = _transcript([
        ("That", 10.0, 10.2), ("is", 10.2, 10.3), ("finished.", 10.4, 10.8),
        ("Next", 11.2, 11.4), ("sentence.", 11.4, 11.9),
    ])
    plan = smart_ending.plan_smart_ending(
        {"start": 0, "end": 10.9}, transcript, 30)
    assert plan["reason"] == "breathing_room"
    assert plan["end"] < 11.2


def test_does_not_extend_past_source_or_duration_ceiling():
    transcript = _transcript([
        ("because", 59.0, 59.3), ("it", 59.4, 59.5), ("works.", 59.5, 59.9),
    ])
    plan = smart_ending.plan_smart_ending(
        {"start": 0, "end": 59.2}, transcript, 60, max_duration=60)
    assert plan["end"] <= 60
    assert plan["end"] <= 60.0


def test_does_not_invent_sentence_boundary_when_none_is_nearby():
    transcript = _transcript([
        ("I", 10.0, 10.1), ("think", 10.2, 10.4),
        ("we", 10.5, 10.6), ("should", 10.7, 10.9),
    ])
    plan = smart_ending.plan_smart_ending(
        {"start": 0, "end": 11.0}, transcript, 60)
    assert plan["end"] == 11.0
    assert plan["reason"] == "no_safe_sentence_boundary"


def test_preserves_source_subtitles_when_no_timed_transcript_can_replace_them():
    plan = smart_ending.plan_smart_ending(
        {"start": 0, "end": 20}, {"segments": []}, 30,
        preserve_source_subtitles=True)
    assert plan["enabled"] is True
    assert plan["applied"] is False
    assert plan["fade_out_seconds"] == 0
    assert plan["reason"] == "preserve_source_subtitles"


def test_preserved_source_subtitles_disable_fade_but_allow_safe_extension():
    transcript = _transcript([
        ("because", 19.0, 19.3), ("we", 19.4, 19.5),
        ("finished.", 20.0, 20.5),
    ])
    plan = smart_ending.plan_smart_ending(
        {"start": 0, "end": 19.6}, transcript, 40,
        preserve_source_subtitles=True)
    assert plan["end"] > 19.6
    assert plan["fade_out_seconds"] == 0
    assert plan["subtitle_safe"] is True


def test_visual_only_clip_gets_fade_without_sentence_extension():
    plan = smart_ending.plan_smart_ending(
        {"start": 0, "end": 20}, {"segments": []}, 30)
    assert plan["end"] == 20
    assert plan["fade_out_seconds"] > 0
    assert plan["reason"] == "visual_only_fade"


def test_disabled_setting_leaves_end_and_fade_untouched(monkeypatch):
    monkeypatch.setenv("SMART_ENDING", "0")
    plan = smart_ending.plan_smart_ending(
        {"start": 0, "end": 20}, _transcript([("Done.", 19, 19.5)]), 30)
    assert plan["enabled"] is False
    assert plan["end"] == 20
    assert plan["fade_out_seconds"] == 0


def test_intensity_controls_extension_and_fade_length():
    transcript = _transcript([
        ("because", 19.0, 19.3), ("we", 19.4, 19.5),
        ("finished.", 20.0, 20.5),
    ])
    light = smart_ending.plan_smart_ending(
        {"start": 0, "end": 19.6}, transcript, 40, intensity="light")
    strong = smart_ending.plan_smart_ending(
        {"start": 0, "end": 19.6}, transcript, 40, intensity="strong")
    assert strong["end"] >= light["end"]
    assert strong["fade_out_seconds"] >= light["fade_out_seconds"]


def test_safe_fade_starts_after_last_subtitle_word():
    transcript = _transcript([
        ("Keep", 10.0, 10.2), ("the", 10.3, 10.4), ("caption.", 10.5, 11.0),
    ])
    fade = smart_ending.safe_fade_seconds(transcript, 0, 11.5, 0.4)
    assert 0 < fade <= 0.4
    assert 11.5 - fade >= 11.05


def test_safe_fade_is_disabled_when_source_subtitles_must_be_preserved():
    transcript = _transcript([("Hello.", 1.0, 1.5)])
    assert smart_ending.safe_fade_seconds(
        transcript, 0, 2, 0.4, preserve_source_subtitles=True) == 0


def test_transcript_word_flattening_supports_both_timestamp_shapes():
    transcript = {"segments": [{"words": [
        {"word": " Hello.", "start": 1, "end": 1.5},
        {"w": "world.", "s": 2, "e": 2.5},
    ]}]}
    rows = smart_ending.transcript_words(transcript)
    assert [row["text"] for row in rows] == ["Hello.", "world."]
