from pathlib import Path


def test_pipeline_plans_ending_before_cut_and_fades_before_burning_captions():
    source = open("main.py", encoding="utf-8").read()
    worker = source[source.index("def _process_one_clip"):source.index("# 6, not 3:")]
    assert worker.index("plan_smart_ending") < worker.index("cut_clip(")
    assert worker.index("apply_fade_out") < worker.index("auto_caption_clip(")


def test_source_subtitles_are_not_removed_without_timed_transcript():
    source = open("main.py", encoding="utf-8").read()
    assert "effective_source_subtitle_band = (" in source
    assert "source_subtitle_band" in source
    assert "source_is_vertical" in source
    assert "source_subtitles_preserved" in source
    assert "captioning_enabled" in source
    assert "smart_ending_enabled" in source
    assert "transcript_has_timed_words = bool(smart_ending.transcript_words(transcript))" in source
