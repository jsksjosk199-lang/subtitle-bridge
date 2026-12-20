# Subtitle Bridge

**Check a translated subtitle track against the original timing.**

[简体中文](README.zh-CN.md) · [Example source](examples/source.srt) · [Example translation](examples/localized.srt)

After localization, a cue can get nudged out of sync and the last line can disappear during export. Compare two SRT tracks and get precise cue IDs, file lines, and millisecond deltas.

## Try it

Run from the repository root with Python 3.10 or later.

```shell
python skills/subtitle-bridge/scripts/subtitle_bridge.py examples/source.srt examples/localized.srt
```

The example flags a cue starting 250 ms late and a third cue missing entirely. Add `--format json` for automation and set `--tolerance-ms` to match the handoff spec. The default is 80 ms per cue boundary. The tool reports overlaps within each file and identifies a uniform shift when every boundary moved together.

Keep a blank line between cues. If a second complete timing line appears inside a cue, the checker stops with exit 2 and points to that line. Check both files for a missing separator before rerunning. Arrows in ordinary dialogue such as `A --> B` are fine.

## Working with a rolling transcript

If the source repeats an earlier line in every new cue, [review the repeats in Caption Pace](https://jsksjosk199-lang.github.io/caption-pace/youtube-subtitle-cleaner/) **before** translation. Save a new SRT and use it as the shared timing reference for both languages. Cleaning only one side of an existing pair can change the cue count and break one-to-one alignment.

## Use it with an agent

Copy `skills/subtitle-bridge/` into your client's skills directory. Try “Check the Mandarin SRT against the approved English timings. Use an 80 ms tolerance and list cues to review.”

Use `--match order` for equally sized tracks with renumbered cues in the same order. Both tracks must have one-to-one cue segmentation and UTF-8 encoding. Arbitrary splits, merges, translation quality, and audio alignment need separate review. Exit 0 means no findings, 1 means at least one timing or structure finding, and 2 means an input or option is invalid.

```shell
python -m unittest discover -s tests -v
```
