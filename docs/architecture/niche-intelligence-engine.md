# Niche Intelligence Engine

The Niche Intelligence Engine detects a video's subject niche and presentation format from its transcript, then injects a compact editorial profile into both clip-selection passes.

## Supported niches

- Finance & investment
- Business & entrepreneurship
- Gaming
- Education & learning
- Technology & AI
- Fitness & nutrition
- Sports
- Marketing & communications
- Storytelling
- Podcast & conversation
- General fallback

The format detector separately identifies podcast/interview, tutorial/demo, livestream/streaming, and lecture/conference. A finance podcast is labelled as finance with podcast format, rather than being forced into a single format category.

## How selection adapts

Each niche profile supplies editorial priorities and things to avoid. Finance favours concrete amounts, percentages, risk/reward trade-offs and useful decisions while discouraging unsupported profit promises. Gaming favours clutch plays, surprising mechanics and clear setup/payoff. Education favours self-contained explanations and useful examples.

The profile is passed to both the window-scoring prompt and the detailed clip-extraction prompt. It is a ranking lens, not a hard filter: an exceptional moment from another subject is still eligible.

## Confidence and fallback

The classifier is deterministic and uses the transcript only. Its confidence is a heuristic signal, not a calibrated probability. Short or ambiguous transcripts fall back to broad criteria; a detected podcast format may use the podcast profile when no subject niche is clear.

The visual-only pipeline classifies the combined AI-generated clip descriptions, titles and hooks. It cannot infer a niche from pixels with certainty, so low-confidence output falls back to general criteria.

## Manual override

Set CLIP_NICHE in .env to auto (default) or one of: general, podcast, business, finance, gaming, education, tech, fitness, sports, marketing, storytelling.

A manual selection takes precedence over transcript detection. This is local configuration; no external classifier or additional API call is used.
