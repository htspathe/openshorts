"""Deterministic editorial QC for generated short-form clips (stdlib only)."""
import math
import re

_WORD_RE = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)
_CONTEXT_OPENERS = {
    "and", "but", "because", "so", "then", "this", "that", "it", "he", "she",
    "they", "we", "which", "there", "mais", "donc", "alors", "parce", "et",
    "ce", "cette", "ces", "ça", "cela", "il", "elle", "ils", "elles", "on",
    "qui", "que", "pero", "porque", "entonces", "y", "esto", "esta", "ese",
    "esa", "él", "ella", "ellos", "ellas",
}
_CONTEXT_ENDINGS = {
    "and", "but", "because", "to", "of", "for", "with", "which", "that", "or",
    "if", "as", "than", "et", "mais", "parce", "pour", "de", "du", "des",
    "avec", "que", "donc", "ou", "si", "sur", "dans", "y", "pero", "porque",
    "para", "con",
}
_MESSAGES = {
    "boundary_adjusted": "A timestamp was nudged back inside the source video.",
    "long_lead_silence": "There is a long pause before the first spoken word.",
    "long_tail_silence": "There is a long pause after the last spoken word.",
    "long_internal_pause": "The clip contains a long gap between spoken words.",
    "low_speech_coverage": "Speech occupies only a small part of this clip.",
    "no_speech_in_clip": "No transcript words overlap this selected clip.",
    "low_speech_density": "The clip has unusually few spoken words for its duration.",
    "very_few_words": "There are too few transcript words to judge the clip confidently.",
    "context_dependent_opening": "The opening may depend on context from before the clip.",
    "unfinished_ending": "The final words may lead into a sentence outside the clip.",
}


def _number(value):
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _words(words):
    out = []
    for item in words or []:
        if not isinstance(item, dict):
            continue
        start = _number(item.get("s", item.get("start")))
        end = _number(item.get("e", item.get("end")))
        if start is None or end is None or end <= start:
            continue
        text = str(item.get("w", item.get("word", "")) or "").strip()
        out.append({"start": start, "end": end, "text": text})
    return sorted(out, key=lambda x: (x["start"], x["end"]))


def _tokens(text):
    return _WORD_RE.findall(str(text or "").casefold())


def _union_seconds(intervals):
    if not intervals:
        return 0.0
    ordered = sorted(intervals)
    start, end = ordered[0]
    total = 0.0
    for next_start, next_end in ordered[1:]:
        if next_start <= end:
            end = max(end, next_end)
        else:
            total += end - start
            start, end = next_start, next_end
    return total + end - start


def _grade(score):
    if score is None:
        return "unrated"
    return "strong" if score >= 85 else "acceptable" if score >= 70 else "review"


def assess_clip(clip, words, video_duration, min_duration=15.0,
                max_duration=60.0, boundary_tolerance=0.5):
    """Assess boundaries and transcript structure without changing virality score.

    Only structural failures reject a clip. Editorial/context warnings are
    retained for human review, so a valid moment is never silently discarded.
    """
    clip = clip if isinstance(clip, dict) else {}
    start, end, source = (_number(clip.get("start")), _number(clip.get("end")),
                          _number(video_duration))
    lo, hi = _number(min_duration), _number(max_duration)
    lo = 15.0 if lo is None else max(0.0, lo)
    hi = 60.0 if hi is None else max(lo, hi)
    tol_value = _number(boundary_tolerance)
    tol = max(0.0, 0.5 if tol_value is None else tol_value)

    errors, flags, metrics = [], [], {}
    if start is None or end is None or source is None or source <= 0 or end <= start:
        errors.append("invalid_timestamps")
    elif start < -tol or start > source + tol or end < -tol or end > source + tol:
        errors.append("outside_source")
    if errors:
        return {
            "eligible": False, "score": 0, "grade": "rejected", "flags": [],
            "messages": ["The selected time range is invalid or outside the source video."],
            "rejection_reasons": sorted(set(errors)), "metrics": metrics,
            "normalized_start": None, "normalized_end": None,
        }

    ns, ne = min(max(0.0, start), source), min(max(0.0, end), source)
    if ne <= ns:
        errors.append("invalid_timestamps")
    if ns != start or ne != end:
        flags.append("boundary_adjusted")
    seconds = ne - ns
    metrics.update({"duration_seconds": round(seconds, 3),
                    "source_duration_seconds": round(source, 3)})
    if seconds < lo - tol or seconds > hi + tol:
        errors.append("duration_out_of_range")
    if errors:
        return {
            "eligible": False, "score": 0, "grade": "rejected", "flags": flags,
            "messages": ["The selected duration is outside the requested clip range."],
            "rejection_reasons": sorted(set(errors)), "metrics": metrics,
            "normalized_start": round(ns, 3), "normalized_end": round(ne, 3),
        }

    words = _words(words)
    metrics["transcript_available"] = bool(words)
    if not words:
        metrics.update({"word_count": 0, "speech_coverage": None,
                        "words_per_minute": None, "leading_silence_seconds": None,
                        "trailing_silence_seconds": None, "max_internal_gap_seconds": None})
        return {
            "eligible": True, "score": None, "grade": "unrated", "flags": flags,
            "messages": ["No transcript was available; only timestamps and duration were checked."],
            "rejection_reasons": [], "metrics": metrics,
            "normalized_start": round(ns, 3), "normalized_end": round(ne, 3),
        }

    selected = [w for w in words if w["end"] > ns and w["start"] < ne]
    score = 100 - (2 if "boundary_adjusted" in flags else 0)
    if not selected:
        flags.append("no_speech_in_clip")
        score -= 55
        metrics.update({"word_count": 0, "speech_coverage": 0.0,
                        "words_per_minute": 0.0, "leading_silence_seconds": round(seconds, 3),
                        "trailing_silence_seconds": round(seconds, 3),
                        "max_internal_gap_seconds": None})
    else:
        intervals = [(max(ns, w["start"]), min(ne, w["end"])) for w in selected]
        coverage = min(1.0, _union_seconds(intervals) / max(seconds, 1e-6))
        lead = max(0.0, selected[0]["start"] - ns)
        tail = max(0.0, ne - selected[-1]["end"])
        gaps = [max(0.0, selected[i + 1]["start"] - selected[i]["end"])
                for i in range(len(selected) - 1)]
        max_gap = max(gaps, default=0.0)
        tokens = [token for w in selected for token in _tokens(w["text"])]
        count = len(tokens)
        wpm = count * 60.0 / max(seconds, 1e-6)
        metrics.update({"word_count": count, "speech_coverage": round(coverage, 3),
                        "words_per_minute": round(wpm, 1),
                        "leading_silence_seconds": round(lead, 3),
                        "trailing_silence_seconds": round(tail, 3),
                        "max_internal_gap_seconds": round(max_gap, 3)})
        if lead > 1.25:
            flags.append("long_lead_silence")
            score -= min(18, int(round((lead - 1.25) * 8)))
        if tail > 1.5:
            flags.append("long_tail_silence")
            score -= min(18, int(round((tail - 1.5) * 8)))
        if max_gap > 4.0:
            flags.append("long_internal_pause")
            score -= min(15, int(round((max_gap - 4.0) * 3)))
        if coverage < 0.22:
            flags.append("low_speech_coverage")
            score -= 15 if coverage < 0.10 else 8
        if wpm < 12:
            flags.append("low_speech_density")
            score -= 10
        elif wpm < 24:
            score -= 4
        if count < 3:
            flags.append("very_few_words")
            score -= 15
        if tokens and tokens[0] in _CONTEXT_OPENERS:
            flags.append("context_dependent_opening")
            score -= 12
        if tokens and tokens[-1] in _CONTEXT_ENDINGS:
            flags.append("unfinished_ending")
            score -= 12

    flags = list(dict.fromkeys(flags))
    score = max(0, min(100, int(score)))
    return {
        "eligible": True, "score": score, "grade": _grade(score), "flags": flags,
        "messages": [_MESSAGES[f] for f in flags if f in _MESSAGES],
        "rejection_reasons": [], "metrics": metrics,
        "normalized_start": round(ns, 3), "normalized_end": round(ne, 3),
    }


def assess_clips(clips, words, video_duration, min_duration=15.0,
                 max_duration=60.0):
    """Attach editorial_qc to accepted clips; return them and safe rejections."""
    accepted, rejected = [], []
    for index, clip in enumerate(clips or []):
        if not isinstance(clip, dict):
            rejected.append({"index": index, "reason_codes": ["invalid_clip"],
                             "messages": ["The model returned a clip that is not an object."]})
            continue
        assessment = assess_clip(clip, words, video_duration, min_duration, max_duration)
        if not assessment["eligible"]:
            rejected.append({"index": index, "start": clip.get("start"), "end": clip.get("end"),
                             "reason_codes": assessment["rejection_reasons"],
                             "messages": assessment["messages"]})
            continue
        clip["start"] = assessment.pop("normalized_start")
        clip["end"] = assessment.pop("normalized_end")
        clip["editorial_qc"] = assessment
        accepted.append(clip)
    return accepted, rejected
