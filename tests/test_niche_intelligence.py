import niche_intelligence as niche


def test_french_finance_transcript_is_classified_as_finance():
    result = niche.classify_niche(
        "Dans cet épisode, on parle d'investissements, de rendements, "
        "de portefeuilles, de bourse et de dividendes."
    )
    assert result["niche"] == "finance"
    assert result["format"] == "podcast"
    assert result["source"] == "automatic"
    assert 0 < result["confidence"] <= 1
    assert "investissement" in result["signals"]


def test_business_transcript_is_not_mislabelled_as_finance():
    result = niche.classify_niche(
        "Notre startup a trouvé son product market fit. "
        "Le fondateur explique les ventes, le recrutement et la croissance."
    )
    assert result["niche"] == "business"


def test_multiword_phrases_and_simple_plurals_are_matched():
    result = niche.classify_niche(
        "Notre startup travaille sur le product market fit et la customer acquisition."
    )
    assert result["niche"] == "business"
    assert "product market fit" in result["signals"] or "customer acquisition" in result["signals"]


def test_gaming_transcript_detects_video_game_content():
    result = niche.classify_niche(
        "On lance le gameplay de Minecraft. Ce boss fight est incroyable, "
        "puis on tente un speedrun."
    )
    assert result["niche"] == "gaming"


def test_technology_ai_transcript_detects_ai_and_software():
    result = niche.classify_niche(
        "On construit un agent IA avec Python, une API et un LLM. "
        "Je montre l'automatisation et le prompt engineering."
    )
    assert result["niche"] == "technology_ai"


def test_education_transcript_detects_learning_content():
    result = niche.classify_niche(
        "Dans ce cours, je vais expliquer le concept, faire un exercice "
        "et montrer une méthode pour apprendre."
    )
    assert result["niche"] == "education"


def test_format_is_detected_separately_from_the_niche():
    result = niche.classify_niche(
        "Bienvenue dans ce podcast. Notre invité explique son investissement "
        "et son portefeuille."
    )
    assert result["niche"] == "finance"
    assert result["format"] == "podcast"


def test_generic_interview_uses_podcast_fallback_profile():
    result = niche.classify_niche(
        "Dans cet épisode, notre invité partage son expérience et répond "
        "aux questions pendant cette conversation."
    )
    assert result["niche"] == "podcast"
    assert result["source"] == "fallback"


def test_uninformative_transcript_falls_back_to_general():
    result = niche.classify_niche("Bonjour à toutes et à tous.")
    assert result["niche"] == "general"
    assert result["confidence"] < 0.55


def test_manual_override_takes_precedence():
    result = niche.classify_niche(
        "Aujourd'hui nous parlons de jeux vidéo et de gameplay.",
        override="finance",
    )
    assert result["niche"] == "finance"
    assert result["source"] == "manual"
    assert result["confidence"] == 1.0


def test_aliases_are_supported_for_manual_override():
    result = niche.classify_niche("Une vidéo sur les affaires.", override="entrepreneurship")
    assert result["niche"] == "business"
    assert result["source"] == "manual"


def test_unknown_override_does_not_crash_or_force_a_profile():
    result = niche.classify_niche("Bonjour à toutes et à tous.", override="made_up_niche")
    assert result["niche"] == "general"
    assert result["source"] == "fallback"


def test_prompt_context_contains_specific_editorial_guidance():
    profile = niche.classify_niche(
        "Investissement, bourse, rendement, dividendes et portefeuille."
    )
    prompt = niche.prompt_context(profile)
    assert "Finance" in prompt
    assert "Risk/reward" in prompt
    assert "guaranteed returns" in prompt


def test_low_confidence_prompt_does_not_force_a_niche():
    profile = niche.classify_niche("Bonjour.")
    prompt = niche.prompt_context(profile)
    assert "No clear subject niche" in prompt
    assert "not a hard filter" in prompt


def test_annotate_clips_preserves_existing_viral_score():
    clips = [{"start": 0, "end": 30, "predicted_score": 94}]
    profile = niche.classify_niche("Investissement, bourse et rendement.")
    returned = niche.annotate_clips(clips, profile)
    assert returned is clips
    assert clips[0]["predicted_score"] == 94
    assert clips[0]["niche_profile"]["niche"] == "finance"
    assert clips[0]["niche_profile"]["label"] == profile["label"]
