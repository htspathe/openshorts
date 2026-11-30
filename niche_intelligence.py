"""Deterministic niche and format detection for niche-aware clip selection.

No network calls or extra dependencies. The classifier uses transcript signals;
a manual CLIP_NICHE override is available for creators who know the source niche.
"""
import re
import unicodedata


_PROFILES = {
    "finance": {
        "label": "Finance & investissement",
        "terms": [
            ("investissement", 3), ("investir", 2), ("investment", 3),
            ("investing", 3), ("bourse", 3), ("stock market", 3),
            ("marché financier", 3), ("portefeuille", 2), ("portfolio", 2),
            ("rendement", 2), ("return on investment", 3), ("dividende", 2),
            ("dividend", 2), ("trading", 2), ("cryptomonnaie", 3),
            ("cryptocurrency", 3), ("crypto", 2), ("etf", 2),
            ("compound interest", 3), ("intérêt composé", 3),
            ("taux d'intérêt", 2), ("interest rate", 2), ("épargne", 2),
            ("savings", 1), ("budget", 1), ("cash flow", 2),
            ("cashflow", 2), ("revenue", 1), ("profit", 1), ("finance", 2),
            ("financial", 1), ("actions en bourse", 3), ("obligation", 2),
            ("debt", 1), ("crédit", 1), ("credit score", 2),
        ],
        "priorities": [
            "Concrete money decisions, amounts, percentages and comparisons",
            "Risk/reward trade-offs, mistakes, market consequences and practical tactics",
            "Specific examples that explain why a financial choice matters",
        ],
        "avoid": [
            "Unsubstantiated profit promises, guaranteed returns or sensational price predictions",
            "Clips that omit a material risk, condition or qualification",
        ],
    },
    "business": {
        "label": "Business & entrepreneuriat",
        "terms": [
            ("entrepreneuriat", 3), ("entrepreneur", 2), ("entrepreneurs", 2),
            ("startup", 3), ("start up", 3), ("founder", 2), ("fondateur", 2),
            ("business model", 3), ("business plan", 2), ("chiffre d'affaires", 2),
            ("revenue", 2), ("profit", 2), ("marge", 2), ("margin", 2),
            ("sales", 2), ("vente", 2), ("ventes", 2), ("customer acquisition", 3),
            ("acquisition client", 3), ("client", 1), ("scaling", 2),
            ("croissance", 2), ("growth", 2), ("recrutement", 2), ("hiring", 2),
            ("management", 1), ("leadership", 1), ("cash flow", 1),
            ("product market fit", 3), ("business", 1), ("entreprise", 1),
            ("small business", 2), ("ecommerce", 2), ("e commerce", 2),
        ],
        "priorities": [
            "Customer problems, founder decisions and practical business trade-offs",
            "Sales, pricing, hiring, growth, operations and measurable outcomes",
            "Specific case studies, mistakes and repeatable tactics",
        ],
        "avoid": [
            "Generic motivational statements without a concrete business insight",
            "Growth or revenue claims that the source does not substantiate",
        ],
    },
    "gaming": {
        "label": "Gaming & jeux vidéo",
        "terms": [
            ("video game", 3), ("jeu vidéo", 3), ("gaming", 3), ("gamer", 2),
            ("gameplay", 3), ("speedrun", 3), ("battle royale", 3),
            ("minecraft", 3), ("fortnite", 3), ("roblox", 3), ("grand theft auto", 3),
            ("gta", 2), ("playstation", 2), ("xbox", 2), ("nintendo", 2),
            ("boss fight", 3), ("boss", 1), ("quest", 2), ("mission", 1),
            ("level", 1), ("ranked", 2), ("npc", 2), ("loot", 2),
            ("fps", 2), ("controller", 1), ("streamer", 1), ("twitch", 1),
            ("patch notes", 2), ("game update", 2), ("gaming setup", 2),
        ],
        "priorities": [
            "Clutch plays, surprising mechanics, fails, reveals and strong reactions",
            "Clear setup-to-payoff sequences, with enough game context to understand the moment",
            "Distinctive challenges, discoveries and game-specific details",
        ],
        "avoid": [
            "Random gameplay without a clear event or payoff",
            "Removing the few seconds of setup needed to understand a play",
        ],
    },
    "education": {
        "label": "Éducation & apprentissage",
        "terms": [
            ("apprendre", 2), ("learning", 2), ("expliquer", 2), ("explanation", 2),
            ("cours", 2), ("lesson", 2), ("leçon", 2), ("tutoriel", 3),
            ("tutorial", 3), ("how to", 2), ("pas à pas", 2), ("step by step", 2),
            ("exercice", 2), ("exercise", 1), ("définition", 2), ("definition", 2),
            ("concept", 1), ("étudiant", 1), ("student", 1), ("professeur", 1),
            ("teacher", 1), ("school", 1), ("école", 1), ("révision", 2),
            ("revision", 1), ("study", 1), ("méthode", 1), ("method", 1),
            ("science", 1), ("mathematics", 1), ("mathématiques", 1),
        ],
        "priorities": [
            "A clear misconception corrected or a difficult idea made simple",
            "One useful concept, demonstrated step or concrete example per clip",
            "A self-contained explanation with a clear takeaway",
        ],
        "avoid": [
            "Definitions with no explanation or practical example",
            "Clips that depend on an earlier lesson or missing visual material",
        ],
    },
    "technology_ai": {
        "label": "Technologie & intelligence artificielle",
        "terms": [
            ("intelligence artificielle", 3), ("artificial intelligence", 3),
            ("machine learning", 3), ("deep learning", 3),
            ("large language model", 3), ("llm", 2), ("chatgpt", 3),
            ("openai", 2), ("gemini", 2), ("claude", 2), ("qwen", 2),
            ("prompt engineering", 3), ("prompt", 1), ("api", 1),
            ("python", 2), ("programming", 2), ("programmation", 2),
            ("code", 1), ("coding", 2), ("software", 1), ("logiciel", 1),
            ("automation", 2), ("automatisation", 2), ("agent ia", 3),
            ("ai agent", 3), ("neural network", 3), ("réseau neuronal", 3),
            ("cybersecurity", 3), ("cybersécurité", 3), ("pentest", 3),
            ("hacking", 2), ("devops", 2), ("devsecops", 3),
            ("cloud computing", 2), ("open source", 1), ("robotics", 2),
        ],
        "priorities": [
            "Concrete demos, workflows, tool comparisons and visible before/after results",
            "Measurable speed, cost, quality or capability differences",
            "Specific technical insights, implementation steps and real limitations",
        ],
        "avoid": [
            "Claims about AI capabilities that are not demonstrated in the source",
            "Tool-name lists with no useful result, explanation or workflow",
        ],
    },
    "fitness": {
        "label": "Fitness & nutrition",
        "terms": [
            ("musculation", 3), ("bodybuilding", 3), ("fitness", 2),
            ("workout", 2), ("entraînement", 2), ("training", 1),
            ("hypertrophie", 3), ("hypertrophy", 3), ("prise de masse", 3),
            ("perte de poids", 3), ("weight loss", 3), ("nutrition", 2),
            ("protéine", 2), ("protein", 2), ("calories", 2),
            ("cardio", 2), ("squat", 1), ("deadlift", 2),
            ("bench press", 2), ("programme sportif", 3),
            ("coach sportif", 3), ("récupération musculaire", 2),
        ],
        "priorities": [
            "Demonstrated technique, training mistakes and practical corrections",
            "Measurable progression, routines and nutrition explanations",
            "Clear safety cues when discussing exercise technique",
        ],
        "avoid": [
            "Guaranteed body transformations or exaggerated health outcomes",
            "Technique advice stripped of essential safety context",
        ],
    },
    "sports": {
        "label": "Sport & compétition",
        "terms": [
            ("football", 2), ("soccer", 2), ("basketball", 2), ("tennis", 2),
            ("champions league", 3), ("premier league", 3), ("nba", 3),
            ("ligue", 1), ("match", 1), ("but", 1), ("goal", 2),
            ("tactique", 2), ("tactics", 2), ("coach", 1), ("athlète", 2),
            ("athlete", 2), ("sport", 1), ("sports", 1), ("ufc", 3),
            ("boxing", 2), ("boxe", 2), ("marathon", 2), ("world cup", 3),
            ("coupe du monde", 3), ("transfert", 2), ("transfer", 2),
        ],
        "priorities": [
            "Decisive plays, dramatic finishes, tactical insight and strong reactions",
            "Keep the score, opponent or match situation needed to understand the moment",
            "Specific skills, decisions and turning points",
        ],
        "avoid": [
            "A highlight without enough context to understand what happened",
            "Unsupported claims about players, results or performance",
        ],
    },
    "marketing": {
        "label": "Marketing & communication",
        "terms": [
            ("marketing", 3), ("branding", 3), ("brand strategy", 3),
            ("publicité", 2), ("advertising", 2), ("campaign", 2),
            ("campagne", 2), ("conversion", 2), ("funnel", 2),
            ("entonnoir de vente", 3), ("social media", 2),
            ("réseaux sociaux", 2), ("seo", 2), ("copywriting", 3),
            ("email marketing", 3), ("content marketing", 3),
            ("community management", 2), ("engagement rate", 2),
            ("taux de conversion", 3), ("acquisition", 1),
        ],
        "priorities": [
            "Campaign results, creative tests and specific customer insights",
            "Hooks, positioning, conversion tactics and measurable outcomes",
            "Practical examples that can be applied by a creator or business",
        ],
        "avoid": [
            "Generic growth hacks without evidence or implementation detail",
            "Confusing reach, engagement and sales as if they were the same metric",
        ],
    },
    "storytelling": {
        "label": "Storytelling & récits",
        "terms": [
            ("storytime", 3), ("story time", 3), ("histoire vraie", 3),
            ("true story", 3), ("témoignage", 2), ("anecdote", 2),
            ("récit", 2), ("narrative", 2), ("plot twist", 3),
            ("retournement de situation", 3), ("parcours personnel", 2),
            ("personal journey", 2), ("drama", 1), ("confession", 2),
            ("je me souviens", 1), ("one day", 1),
        ],
        "priorities": [
            "A strong turning point, conflict, reveal, emotional beat or unexpected outcome",
            "Preserve the minimum setup needed to make the payoff land",
            "Prefer a complete mini-story over a disconnected dramatic sentence",
        ],
        "avoid": [
            "Spoiling the payoff in the opening hook",
            "Removing essential names, stakes or chronology",
        ],
    },
    "podcast": {
        "label": "Podcast & conversation",
        "terms": [
            # Explicit podcast/roundtable signals only. Generic interview cues
            # belong to the separate format detector, not the subject niche.
            ("podcast", 3), ("roundtable", 2), ("table ronde", 2),
        ],
        "priorities": [
            "Strong opinions, disagreement, surprising answers and personal anecdotes",
            "A concise exchange that makes sense without the full episode",
            "Clear speaker context when a question and answer are separated",
        ],
        "avoid": [
            "Long greetings, housekeeping and conversational filler",
            "An answer that depends on an unheard question",
        ],
    },
    "general": {
        "label": "Général",
        "terms": [],
        "priorities": [
            "A strong opening, novelty, emotion, conflict or a clear payoff",
            "Specific facts and moments that make sense to a cold viewer",
            "A complete standalone idea rather than generic topic coverage",
        ],
        "avoid": [
            "Filler, repeated points, generic introductions and unsupported claims",
        ],
    },
}

_ALIASES = {
    "auto": "auto", "general": "general", "podcast": "podcast",
    "business": "business", "entrepreneurship": "business", "entrepreneuriat": "business",
    "finance": "finance", "financial": "finance",
    "gaming": "gaming", "game": "gaming",
    "education": "education", "educational": "education",
    "tech": "technology_ai", "technology": "technology_ai", "ai": "technology_ai",
    "technology_ai": "technology_ai",
    "fitness": "fitness", "nutrition": "fitness",
    "sports": "sports", "sport": "sports",
    "marketing": "marketing", "storytelling": "storytelling",
}

_FORMATS = {
    "podcast": {
        "label": "Podcast / interview",
        "terms": [("podcast", 3), ("interview", 2), ("interviewé", 2),
                  ("entretien", 2), ("invité", 2), ("guest", 2), ("host", 1),
                  ("épisode", 2), ("episode", 1), ("conversation", 1),
                  ("table ronde", 2), ("roundtable", 2)],
    },
    "tutorial": {
        "label": "Tutoriel / démonstration",
        "terms": [("tutoriel", 3), ("tutorial", 3), ("how to", 2),
                  ("step by step", 2), ("pas à pas", 2), ("walkthrough", 2),
                  ("démonstration", 2), ("demo", 1), ("guide", 1)],
    },
    "livestream": {
        "label": "Live / streaming",
        "terms": [("livestream", 3), ("live stream", 3), ("en direct", 3),
                  ("twitch", 2), ("streamer", 1), ("stream", 1),
                  ("live chat", 2)],
    },
    "lecture": {
        "label": "Conférence / cours",
        "terms": [("keynote", 3), ("conférence", 2), ("conference", 2),
                  ("webinaire", 2), ("webinar", 2), ("masterclass", 2),
                  ("cours magistral", 3)],
    },
}

_WORD_BREAK = re.compile(r"[^a-z0-9]+")


def _normalise(value):
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " " + _WORD_BREAK.sub(" ", value).strip() + " "


def _score_terms(text, terms):
    scores = 0
    matched = []
    seen = set()
    for phrase, weight in terms:
        needle = _normalise(phrase).strip()
        if not needle or needle in seen:
            continue
        seen.add(needle)
        parts = [re.escape(part) for part in needle.split()]
        # Accept a simple plural on the final word (e.g. investment(s),
        # dividende(s), tutoriel(s)) without fuzzy substring matches.
        parts[-1] += "s?"
        pattern = re.compile(r"(?<![a-z0-9])" + r"\\s+".join(parts) + r"(?![a-z0-9])")
        count = len(pattern.findall(text))
        if count:
            points = int(weight) * min(count, 3)
            scores += points
            matched.append((points, phrase))
    matched.sort(key=lambda item: (-item[0], item[1]))
    return scores, [phrase for _, phrase in matched[:5]]


def _format_profile(text):
    ranked = []
    for key, profile in _FORMATS.items():
        score, signals = _score_terms(text, profile["terms"])
        ranked.append((score, key, signals))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    score, key, signals = ranked[0]
    if score < 2:
        return "unknown", "Format non déterminé", 0.0, []
    second = ranked[1][0] if len(ranked) > 1 else 0
    confidence = min(0.97, 0.55 + min(score, 6) * 0.05 + min(score - second, 4) * 0.04)
    return key, _FORMATS[key]["label"], round(confidence, 3), signals


def classify_niche(transcript, override=None):
    """Classify a transcript into a niche and format; accepts an optional override.

    Confidence is a heuristic signal, not a calibrated probability. Unknown or
    short transcripts fall back to broad criteria instead of forcing a niche.
    """
    normalised = _normalise(transcript)
    format_id, format_label, format_confidence, format_signals = _format_profile(normalised)

    requested = str(override or "auto").strip().casefold().replace("-", "_")
    requested = _ALIASES.get(requested, requested)
    if requested != "auto" and requested in _PROFILES:
        profile = _PROFILES[requested]
        return {
            "niche": requested, "label": profile["label"], "confidence": 1.0,
            "source": "manual", "format": format_id, "format_label": format_label,
            "format_confidence": format_confidence, "signals": [],
            "priorities": list(profile["priorities"]), "avoid": list(profile["avoid"]),
        }

    ranked = []
    for key, profile in _PROFILES.items():
        if key == "general":
            continue
        score, signals = _score_terms(normalised, profile["terms"])
        ranked.append((score, key, signals))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    best_score, best_key, best_signals = ranked[0]
    second_score = ranked[1][0] if len(ranked) > 1 else 0

    if best_score < 2:
        niche = "podcast" if format_id == "podcast" else "general"
        confidence = 0.58 if niche == "podcast" else 0.25
        source = "fallback"
        signals = format_signals if niche == "podcast" else []
    else:
        niche = best_key
        margin = max(0, best_score - second_score)
        confidence = min(0.97, 0.42 + min(best_score, 8) * 0.045 + min(margin, 4) * 0.04)
        source = "automatic"
        signals = best_signals

    profile = _PROFILES[niche]
    return {
        "niche": niche, "label": profile["label"], "confidence": round(confidence, 3),
        "source": source, "format": format_id, "format_label": format_label,
        "format_confidence": format_confidence, "signals": signals,
        "priorities": list(profile["priorities"]), "avoid": list(profile["avoid"]),
    }


def prompt_context(profile):
    """Build compact, curated instructions for the scoring and detail prompts."""
    profile = profile if isinstance(profile, dict) else {}
    label = str(profile.get("label") or "Général")
    confidence = float(profile.get("confidence") or 0.0)
    source = str(profile.get("source") or "fallback")
    format_label = str(profile.get("format_label") or "Format non déterminé")
    priorities = profile.get("priorities") or _PROFILES["general"]["priorities"]
    avoid = profile.get("avoid") or _PROFILES["general"]["avoid"]
    signals = profile.get("signals") or []
    lines = [
        "NICHE INTELLIGENCE — ADAPT THE EDITORIAL CRITERIA",
        f"Primary niche: {label}. Format: {format_label}.",
    ]
    if source == "manual":
        lines.append("The creator selected this niche manually; apply its criteria confidently.")
    elif source == "fallback":
        lines.append("No clear subject niche was detected. Use broad criteria and treat the format as a light hint only.")
    elif confidence < 0.55:
        lines.append("Detection confidence is low. Treat this as a weak hint and use broad standalone-clip criteria first.")
    else:
        lines.append(f"Detected from transcript signals (heuristic confidence: {round(confidence * 100)}%).")
    if signals:
        lines.append("Supporting transcript signals: " + ", ".join(str(x) for x in signals[:4]) + ".")
    lines.append("Prioritise: " + "; ".join(str(x) for x in priorities[:3]) + ".")
    lines.append("Avoid: " + "; ".join(str(x) for x in avoid[:2]) + ".")
    lines.append("The niche is a ranking lens, not a hard filter: keep any genuinely exceptional moment.")
    return "\n".join(lines)


def annotate_clips(clips, profile):
    """Attach a JSON-safe copy of the detected profile to every clip."""
    if not isinstance(profile, dict):
        return clips
    for clip in clips or []:
        if isinstance(clip, dict):
            clip["niche_profile"] = {
                **profile,
                "signals": list(profile.get("signals") or []),
                "priorities": list(profile.get("priorities") or []),
                "avoid": list(profile.get("avoid") or []),
            }
    return clips
