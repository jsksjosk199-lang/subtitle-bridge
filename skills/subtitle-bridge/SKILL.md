---
name: subtitle-bridge
description: Compare timing and cue coverage of a source SRT and a localized SRT with intended one-to-one segmentation. Use for subtitle handoff to find cue drift, missing IDs, extra IDs, and overlapping intervals.
---

# Subtitle bridge

1. Identify the original timing reference and the localized candidate. Confirm both are SubRip tracks with intended one-to-one cue segmentation. Pair by ID when stable cue IDs were preserved. Use order pairing only if the editor renumbered the cues while preserving order and count.
2. Resolve `scripts/subtitle_bridge.py` from this skill. Run `python <script> <source.srt> <localized.srt> --tolerance-ms <ms> --format json`. The default tolerance is 80 ms at each boundary. Override it when the delivery defines another requirement.
3. Report whether any cues are missing or extra, the exact candidate line and both deltas for each timing failure, and any overlap in either input. A positive delta means the localized boundary is later.
4. Report a uniform shift only if all paired boundaries show the same shift. If cues were intentionally split or merged, obtain the intended alignment before making a sync judgment.

The checker reads UTF-8 SRT and leaves both tracks untouched. It compares timestamps and structure. Audio sync, translation quality and legibility need separate review.

Exit 0 means no findings, 1 means there are findings, and 2 means input or options prevented a comparison. For an unexpected timing line inside a cue, report the file and line from stderr and check for a missing blank separator before the next cue ID. Do not infer cue coverage from incomplete input.
