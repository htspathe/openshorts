# Editorial Quality Gate

OpenShorts keeps its AI \`predicted_score\` as the estimate of a clip's audience potential. Editorial QC is a separate deterministic check; it does not predict views or rewrite the model score.

## Checks

For transcript-driven clips it measures valid timestamps, requested duration, word-level transcript overlap, speech coverage, leading/trailing silence, the longest internal pause, approximate word density, and possible context-dependent opening or unfinished ending words.

For silent/visual clips it checks source bounds and duration only. These clips are labelled timing-only rather than given a misleading speech score.

## Reject versus review

Only structural failures are rejected: non-finite or reversed timestamps, ranges outside the source beyond a 0.5-second tolerance, and durations outside the requested band beyond that tolerance. Small timestamp overshoots are clamped and recorded as \`boundary_adjusted\`.

Silence, low speech coverage, low density and context risks are warnings only. Valid candidates remain available for human review even when the QC score is low.

## Dashboard

Each result card shows \`edit QC\` separately from the existing \`viral\` score. Its tooltip explains the warnings.

## Recommended 20–45-second workflow

The existing defaults remain 15–60 seconds for backwards compatibility. To target 20–45 seconds, add these to the local \`.env\`:

\`\`\`dotenv
CLIP_MIN_SECONDS=20
CLIP_MAX_SECONDS=45
\`\`\`

The existing selection prompt and word-boundary snap logic already read these settings, and the QC gate validates the same requested range.
