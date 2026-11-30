"""Subtitle-aware clip endings: safe sentence extension and short audio/video fades.

The planner is deterministic and uses the existing word-level transcript. It
never invents speech or extends beyond the source or configured clip-duration
ceiling. Rendering failures are fail-open: the original clip is kept.
"""
import math
import os
import re
import subprocess
import uuid


_INTENSITIES = {
    "light": {"max_extension": 0.75, "tail_padding": 0.30, "fade": 0.22},
    "balanced": {"max_extension": 1.50, "tail_padding": 0.55, "fade": 0.35},
    "strong": {"max_extension": 2.50, "tail_padding": 0.75, "fade": 0.50},
}
_TERMINAL = re.compile(r"[.!?…][\"'’”)\]}]*$")
_NUMBER = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")


def _number(value, default=None):
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return result if math.isfinite(result) else default


def transcript_words(transcript):
    """Flatten timed transcript words into sorted, JSON-safe dictionaries."""
    rows = []
    if not isinstance(transcript, dict):
        return rows
    for segment in transcript.get("segments") or []:
        if not isinstance(segment, dict):
            continue
        for item in segment.get("words") or []:
            if not isinstance(item, dict):
                continue
            start = _number(item.get("start", item.get("s")))
            end = _number(item.get("end", item.get("e")))
            if start is None or end is None or end <= start:
                continue
            text = str(item.get("word", item.get("w", "")) or "").strip()
            if text:
                rows.append({"text": text, "start": start, "end": end})
    return sorted(rows, key=lambda row: (row["start"], row["end"]))


def _is_sentence_end(text):
    return bool(_TERMINAL.search(str(text or "").strip()))


def _disabled_plan(end, intensity):
    return {
        "enabled": False,
        "applied": False,
        "intensity": intensity,
        "original_end": round(end, 3) if end is not None else None,
        "end": round(end, 3) if end is not None else None,
        "extension_seconds": 0.0,
        "fade_out_seconds": 0.0,
        "fade_applied": False,
        "subtitle_safe": True,
        "reason": "disabled",
    }


def plan_smart_ending(clip, transcript, video_duration, max_duration=60.0,
                      intensity=None, enabled=None, preserve_source_subtitles=False):
    """Plan a safer end timestamp and a fade that starts after the final caption.

    Intensities only change the maximum extension, breathing room and fade
    length. The source transcript remains the authority for caption timing.
    """
    clip = clip if isinstance(clip, dict) else {}
    start = _number(clip.get("start"))
    original_end = _number(clip.get("end"))
    source_duration = _number(video_duration)
    max_duration = _number(max_duration, 60.0)
    selected_intensity = str(
        intensity or os.environ.get("SMART_ENDING_INTENSITY", "balanced")
    ).strip().lower()
    if selected_intensity not in _INTENSITIES:
        selected_intensity = "balanced"
    settings = _INTENSITIES[selected_intensity]
    if enabled is None:
        enabled = os.environ.get("SMART_ENDING", "1").strip() != "0"

    if original_end is None:
        return _disabled_plan(None, selected_intensity)
    if not enabled or start is None or source_duration is None or source_duration <= 0:
        return _disabled_plan(original_end, selected_intensity)

    rows = transcript_words(transcript)
    if preserve_source_subtitles and not rows:
        plan = _disabled_plan(original_end, selected_intensity)
        plan.update({"enabled": True, "reason": "preserve_source_subtitles"})
        return plan

    # No timed speech: do not guess a sentence boundary. A short visual fade
    # is safe only when there are no source subtitles that must remain legible.
    if not rows:
        fade = min(settings["fade"], max(0.0, original_end - start) / 3)
        return {
            "enabled": True,
            "applied": fade >= 0.12,
            "intensity": selected_intensity,
            "original_end": round(original_end, 3),
            "end": round(original_end, 3),
            "extension_seconds": 0.0,
            "fade_out_seconds": round(fade, 3) if fade >= 0.12 else 0.0,
            "fade_applied": False,
            "subtitle_safe": True,
            "reason": "visual_only_fade" if fade >= 0.12 else "no_safe_fade",
        }

    selected = [row for row in rows
                if row["start"] < original_end and row["end"] > start]
    if not selected:
        fade = min(settings["fade"], max(0.0, original_end - start) / 3)
        return {
            "enabled": True,
            "applied": fade >= 0.12,
            "intensity": selected_intensity,
            "original_end": round(original_end, 3),
            "end": round(original_end, 3),
            "extension_seconds": 0.0,
            "fade_out_seconds": round(fade, 3) if fade >= 0.12 else 0.0,
            "fade_applied": False,
            "subtitle_safe": True,
            "reason": "no_speech_in_clip",
        }

    last = selected[-1]
    speech_end = last["end"]
    candidate_end = None
    reason = "no_safe_sentence_boundary"
    max_end = min(source_duration, start + max_duration,
                  original_end + settings["max_extension"])

    last_is_terminal = _is_sentence_end(last["text"])

    # If the proposed cut slices a word, at least finish that word when the
    # configured duration and source bounds allow it.
    if last["end"] > original_end + 0.03:
        candidate_end = last["end"]
        speech_end = candidate_end
        reason = "complete_cut_word"

    # Only continue looking for a later sentence when the last selected word
    # is not already terminal. Otherwise we would accidentally pull the next
    # sentence into a clip that already has a complete ending.
    if not last_is_terminal:
        search_from = max(original_end - 0.12, speech_end - 0.02)
        for row in rows:
            if row["start"] < search_from or row["end"] <= speech_end + 0.02:
                continue
            if row["end"] > max_end:
                break
            if _is_sentence_end(row["text"]):
                candidate_end = row["end"]
                speech_end = row["end"]
                reason = "complete_sentence"
                break

    # A sentence that already ends inside the clip still benefits from a
    # little breathing room, provided the extension stays inside all limits.
    if candidate_end is None and last_is_terminal:
        candidate_end = last["end"]
        speech_end = last["end"]
        reason = "breathing_room"

    new_end = original_end
    if candidate_end is not None and candidate_end > start:
        target_end = candidate_end + settings["tail_padding"]

        # Leave a clean gap before the next spoken word. A sentence can be
        # complete while another sentence starts shortly afterwards; the
        # breathing tail must not drift into that next sentence.
        next_speech_start = next(
            (row["start"] for row in rows
             if row["start"] >= candidate_end - 0.02
             and row["end"] > candidate_end + 0.02),
            None,
        )
        if next_speech_start is not None:
            target_end = min(target_end, max(candidate_end, next_speech_start - 0.05))

        new_end = min(max_end, max(original_end, target_end))
        if new_end < candidate_end:
            new_end = original_end
        elif new_end > original_end + 0.02 and reason == "breathing_room":
            reason = "breathing_room"
    elif reason == "no_safe_sentence_boundary":
        # Do not manufacture a sentence ending. We can still fade after the
        # last spoken word if there is already enough silent tail.
        pass

    available_tail = max(0.0, new_end - speech_end)
    safe_fade = max(0.0, available_tail - 0.08)
    fade = 0.0 if preserve_source_subtitles else min(settings["fade"], safe_fade)
    if fade < 0.12:
        fade = 0.0

    extension = max(0.0, new_end - original_end)
    applied = extension >= 0.02 or fade >= 0.12
    if not applied and reason == "no_safe_sentence_boundary":
        reason = "no_safe_sentence_boundary"
    elif not applied:
        reason = "already_natural"

    return {
        "enabled": True,
        "applied": applied,
        "intensity": selected_intensity,
        "original_end": round(original_end, 3),
        "end": round(new_end, 3),
        "extension_seconds": round(extension, 3),
        "fade_out_seconds": round(fade, 3),
        "fade_applied": False,
        "subtitle_safe": fade == 0.0 or new_end - fade >= speech_end + 0.05,
        "reason": reason,
    }


def safe_fade_seconds(transcript, clip_start, clip_end, desired,
                      preserve_source_subtitles=False):
    """Limit the fade so the last generated subtitle cue has time to finish."""
    if preserve_source_subtitles:
        return 0.0
    desired = max(0.0, _number(desired, 0.0))
    start = _number(clip_start)
    end = _number(clip_end)
    if desired < 0.12 or start is None or end is None or end <= start:
        return 0.0
    rows = [row for row in transcript_words(transcript)
            if row["start"] < end and row["end"] > start]
    if not rows:
        return round(min(desired, (end - start) / 3), 3)
    last_caption_end = max(row["end"] for row in rows)
    available = max(0.0, end - last_caption_end - 0.08)
    fade = min(desired, available)
    return round(fade, 3) if fade >= 0.12 else 0.0


def _probe_duration(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        return None
    return _number((result.stdout or "").strip())


def _has_audio(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
        capture_output=True, text=True, timeout=30)
    return result.returncode == 0 and bool((result.stdout or "").strip())


def apply_fade_out(path, fade_seconds):
    """Apply a final video/audio fade in place; return False without harming the clip."""
    fade = _number(fade_seconds, 0.0)
    if not path or fade is None or fade < 0.12 or not os.path.isfile(path):
        return False
    temp_path = f"{path}.smart-ending-{uuid.uuid4().hex[:8]}.mp4"
    try:
        duration = _probe_duration(path)
        if duration is None or duration < 0.25:
            return False
        fade = min(fade, duration / 3)
        if fade < 0.12:
            return False
        fade_start = max(0.0, duration - fade)
        from ffmpeg_utils import METADATA_SCRUB, QUALITY, video_encode_args

        command = [
            "ffmpeg", "-y", "-loglevel", "error", "-i", path,
            "-map", "0:v:0", "-map", "0:a?",
            "-vf", f"fade=t=out:st={fade_start:.3f}:d={fade:.3f}:color=black",
            *video_encode_args(QUALITY),
        ]
        if _has_audio(path):
            command += ["-af", f"afade=t=out:st={fade_start:.3f}:d={fade:.3f}",
                        "-c:a", "aac"]
        else:
            command += ["-an"]
        command += [*METADATA_SCRUB, "-movflags", "+faststart", temp_path]
        result = subprocess.run(command, capture_output=True, text=True, timeout=1800)
        if (result.returncode != 0 or not os.path.isfile(temp_path)
                or os.path.getsize(temp_path) <= 0):
            detail = (result.stderr or "")[-500:]
            print(f"   ⚠️ Smart ending fade skipped for {os.path.basename(path)}: {detail}")
            return False
        os.replace(temp_path, path)
        return True
    except Exception as exc:
        print(f"   ⚠️ Smart ending fade skipped for {os.path.basename(path)}: {exc}")
        return False
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
