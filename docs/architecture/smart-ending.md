# Smart Ending Engine

The Smart Ending Engine reviews every selected clip before the cut is rendered. It uses the existing word-level transcript and never invents speech.

## Behaviour

- If the cut slices a spoken word, extend to its word end when the source and configured maximum duration allow it.
- If the final phrase is unfinished, look for the next sentence-ending word inside a small, configurable extension window.
- Add a short breathing tail after the final spoken word when possible.
- Apply a short video and audio fade only after the final generated subtitle cue has finished. If there is not enough safe tail, skip the fade rather than fading through readable captions.
- For visual-only clips, use a short fade without extending the source range.
- If source-burned subtitles are detected but there are no timed speech words to replace them, preserve the source subtitle band and do not fade it out.

## Subtitle handling

OpenShorts generates its own ASS captions from word timestamps after the clip has been cut and reframed. Smart Ending updates the clip end before this step, so the same transcript supplies any additional words and their correct relative timestamps. The fade is applied to the clean video before the hook and captions are burned, and its duration is clamped so the last subtitle cue remains fully readable.

The existing burned-subtitle detector identifies source captions that are part of the pixels. On landscape sources with timed speech, the current pipeline removes the detected source subtitle band and generates OpenShorts captions from the audio transcript. On vertical sources where the detector finds burned-in subtitles, it keeps the original subtitle pixels and skips duplicate generated captions. When no timed transcript is available, it also preserves detected source subtitles instead of cropping away the only captions.

## Configuration

Defaults: enabled, balanced intensity. Set in the local .env:

```dotenv
SMART_ENDING=1
SMART_ENDING_INTENSITY=balanced
```

Supported intensities: light, balanced, strong. Set SMART_ENDING=0 to disable both automatic end adjustment and fade. No new dependency is required. Sentence detection and fades use local word timestamps and FFmpeg; source-subtitle inspection reuses the existing Gemini-based burned-subtitle detector.
