# Narration workflow

New narrated planning uses `storyboard-v3`. The selected plain TTS engine is
Kokoro-82M with voice `af_aoede` (American English female, `lang_code="a"`).
Speech clips use mono PCM16 WAV at 24 kHz, speed 1. Script extraction,
Kokoro synthesis, measured timing and NVENC export with AAC audio are implemented.
The first binary-search chapter test is rendered and mechanically verified;
pronunciation and continuous playback acceptance remain pending.
Historical v2 and JSON runs retain their silent path.

## Script ownership and storage

`RUN_DIR/storyboard.md` is the authoritative script. Narration is written with
the scene's visual explanation and source evidence, inside its ordered beats.
Each beat holds one short sentence or closely connected group of sentences, with
one stable narration ID and one visual cue. Split a beat if it needs separate
speech synchronization points. Scene sections group the lines for scene review.

Each v3 beat keeps the v2 Intent / evidence, Before, Choice, Visual evidence,
Sequence and After fields. The former bottom Caption field is no longer
required in v3; old saved plans remain readable but new plans omit it. Replace Estimated seconds with:

- **Narration ID:** scene.beat.voice
- **Narration:** Exact spoken text, without surrounding quotation marks or stage directions.
- **Visual cue:** What appears or changes at the start, during, or after this segment.

Use a unique ID prefixed by the enclosing beat ID. Narration inherits the beat's
source evidence; add narrower claim/line references there when needed. Narration
is source-bound explanation, never an opportunity to add outside facts. Keep
labels/captions separate from spoken text; do not automatically read every label.
All beats in v3 have narration, including the opening title. Put presentation-only
transitions in the adjoining beat rather than inventing silent timed beats.

After script/source/state review:

```bash
pakshi check-storyboard RUN_DIR
pakshi extract-narration RUN_DIR RUN_DIR/narration-script.json
```

Extraction validates the source snapshot and storyboard, preserves segment order,
and records their hashes and the fixed gap. Extraction does not synthesize audio or
certify factual support. Output must be a new file. Extract again to a new file
following edits; never edit the extracted script independently of the storyboard.
The report also lists narration with timing status `awaiting_audio`, without
inventing duration estimates or treatment-time totals.

## Timing contract

Synthesize a clip per segment, avoiding tiny fragments that disrupt natural
speech. Use one chosen voice/settings set and retain exact input text and audio.
Measure each generated clip rather than estimating speech duration from words.
There is exactly **1 second between adjacent narration segments**, including
across scene boundaries. No extra scene pause is added, and there is no automatic
leading or trailing gap. The rerender uses a stated trial value of **0.75 seconds of inserted silence
between sentences** within a beat (`--sentence-pause 0.75`). This value was
chosen as an implementation assumption after the rerender request, not explicitly
selected by the user. The inter-beat gap stays one second. Each sentence is
synthesized separately; its natural leading/trailing silence is retained.
Sentence audio, measured offsets and hashes are retained and validated, and
WebVTT cues exclude the inserted sentence gaps.
The fixed gap is workflow policy, not an LLM-authored beat field. Do not ask the
LLM for pause intent, pause duration, reading holds or estimated seconds.

The generated timing manifest records source/storyboard hashes, segment IDs,
exact TTS input, provider/voice/settings, clip paths/hashes, measured duration,
start/end times and the one-second inter-segment gaps. Segment starts follow the
previous clip's end plus one second. New synthesis retains Kokoro's predicted
word/token boundaries as sentence-local sample offsets in each sentence's `words`
list, copied into the timing manifest. These are model-derived estimates, not
independently measured word alignment; scene/beat timing still follows audio duration.

Narration controls scene/beat boundaries: the visual explanation must remain
active until its narration has finished. It does not set animation speed or
select effects. Preserve Presentation's draw/type/fade choices, normal entrance,
exit, action and character-based typing timings. Choose draw for meaningful
construction. Type section headings. Fade diagram labels, numbers, short formulas and other
mechanism annotations by default. Reserve typing for substantial passages (roughly a sentence or
more) or explanatory body text in text-heavy differences, comparisons and
summaries; short diagram labels still fade there. General text helpers default
to fade, with typing selected explicitly for qualifying passages. Fade supporting
entrances and all exits. Do not replace these choices with uniform fades or
scale action duration as a percentage of the audio clip. Keep the completed
composition visible when speech outlasts its animation. A visual sequence that
cannot fit is a review issue; do not silently compress it or cut off speech.
The title keeps normal motion durations, with its useful composition held until
its narration completes. Do not add caption-reading holds for removed subtext.

## External subtitles

New narrated renders automatically write `MainScene.srt` next to
`MainScene.mp4` in the same numbered media attempt folder. SRT is the desktop
playback default; matching names support player discovery, subject to player
settings. Subtitles remain external and selectable, never burned into frames.

The export command selects format by the output extension:

```bash
pakshi export-subtitles RUN_DIR TIMING_JSON RUN_DIR/media/attempt-001/MainScene.srt
pakshi export-subtitles RUN_DIR TIMING_JSON RUN_DIR/media/attempt-001/MainScene.vtt
```

SRT uses numbered cues and comma millisecond timestamps; WebVTT is retained for
browser `<track>` integration. The exporter validates source/audio bindings,
uses retained word boundaries for new recordings, leaves
gaps uncued and refuses to overwrite existing files. Neither export changes
narration, timing, code or video; no rerender or new synthesis is required.
New word-timed subtitles use at most two explicit lines per entry, each at most
42 characters, with breaks at word boundaries and a preference for punctuation.
Entries start at their first word and end at their last word; sentence, beat and
internal Kokoro output offsets are included. Invalid or missing new word timings
stop export rather than inventing synchronization. A single word longer than the
two-line budget is rejected. Player window width and font size can still cause
additional wrapping. Historical recordings without word data retain their existing
sentence/beat cues; exporting them does not recover word timings. Existing media
and sidecars are not changed automatically.

Verification still retains its historical `narration.vtt` review artifact.

Editing spoken text or TTS settings invalidates clips and downstream timing.
Changing visual cues invalidates animation review/timing. Hash binding prevents
using a manifest from an older storyboard.

## Remaining work and completion checks

**P1 — Improvement, F8:** review pronunciation and continuous playback of the
rendered binary-search trial. The speech/runtime implementation passed 48 tests
and real NVENC/AAC export, duration, cue/gap and decoded-frame checks.

`SpeechTimeline` accepts the embedded manifest segments and implements
`begin(beat_id)` / `end()` measured windows. It waits to cumulative audio times
rounded up to video frames, preventing per-segment rounding drift. Visual actions
must fit within those windows; overruns fail. The opening uses its own measured
segment with `Presentation.title_scene(title, speech_timeline=timeline)` after
`timeline.begin(title_beat_id)`; the helper calls end before its normal exit. The first trial used reviewed direct Manim calls; that trial did not preserve
the intended presentation heuristics. Revised generation must use Presentation
choices and defaults inside these windows, rather than stretching effects.
The runner checks speech-window log order/times and final frame count before
encoding. Audio gaps are exactly one second in PCM; frame alignment and trailing
video padding can differ from audio by less than one 15 fps frame.

Before a future speech trial is marked complete, check clip order, source/wording
fidelity, measured timing, exactly one-second gaps, stale-artifact rejection,
final audio/video durations, audible pronunciation and continuous synchronization
playback. Successful extraction is not a TTS or rendered end-to-end result.
Commands after script review:

```bash
# CUDA_PYTHON is the absolute path to a CUDA-enabled environment's Python.
venv/bin/python -m pakshi.resources --memory-mib 3072 --reserve-mib 3072 \
  NEW_SPEECH_STAGE_FOLDER -- "$CUDA_PYTHON" -m pakshi.cli synthesize \
  RUN_DIR RUN_DIR/speech-001 --script-reviewed
# Write/review scenes.py using measured timing, with a top-level literal
# SPEECH_MANIFEST_SHA256 matching timing.json and embedded segment data.
pakshi render RUN_DIR --code-reviewed --speech-timing RUN_DIR/speech-001/timing.json
```

New synthesis defaults to NVIDIA CUDA and refuses unavailable CUDA without a
CPU fallback. Use a CUDA-enabled PyTorch environment with the project and speech
dependencies available. The user performs any required downloads; synthesis
uses cached model files only. The main `venv` may still contain CPU-only PyTorch:
select the CUDA environment explicitly rather than changing environments silently.
The currently installed CUDA test Python is
`runs/quick_sort_fresh_002/gpu-env/bin/python` (use its absolute path).

Keep the resource wrapper: 3 GiB RAM cap, throttling above 2.25 GiB, zero stage
swap and a 3 GiB desktop reserve. The CUDA allocator is additionally limited to
65% of device memory; this does not cap CUDA context/other GPU allocations.
`gpu-memory.json` retains peak allocated/reserved CUDA bytes, device and torch
version. Continue retaining wrapper RAM samples and peaks alongside this file.
Existing CPU recordings remain valid; changing the default does not rewrite them. Keep
model downloads/caches under ignored run storage, separate from scene execution.
Synthesis output folders must be new and inside the run. Each contains exact
script input, retained clips, combined narration and `timing.json`. The manifest
records Kokoro package version and hashes of the model config, checkpoint and
voice weights. The runner rejects changed script, clips, gaps, settings, combined
audio or a scene bound to a different manifest. No TTS model runs inside Manim.

Trial evidence: `runs/binary_search_speech_001/review.json`, retained WAV clips,
measured timing and environment versions. Output is 208 s; PCM speech plus gaps
is 207.975 s, with 0.025 s of final padding to the video frame boundary.
Model revision is pinned in `pakshi.speech.MODEL_REVISION`. English synthesis
requires spaCy's `en_core_web_sm`; install it before offline use. Set `HF_HOME`
to ignored run storage (the trial uses `runs/.kokoro-cache`) for model caching.

User feedback (2026-12-10) rejects the first trial's animation treatment and
bottom subtext. Its mechanical checks remain evidence, not animation acceptance.
The existing MP4 remains historical until a revision is rendered.

Revised test: `runs/binary_search_speech_002/` retains the subtitle-only
54-sentence revision, 0.75 s sentence pause trial, one-second beat gaps, normal
Presentation effects and 243.4 s NVENC video. Subtitle text is not burned in.
Mechanical checks and sampled inspection passed; continuous playback and
pronunciation remain unreviewed. Earlier test files remain unchanged.
