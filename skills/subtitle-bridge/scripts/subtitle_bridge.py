#!/usr/bin/env python3
"""Compare cue timings between a source SubRip track and a localized track."""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from statistics import median_low

CLOCK = r"([0-9]{2,}):([0-5][0-9]):([0-5][0-9])[,.]([0-9]{3})"
TIMING = re.compile(rf"^\s*{CLOCK}\s+-->\s+{CLOCK}(?:\s+[^\r\n]+)?\s*$")


@dataclass(frozen=True)
class Cue:
    number: int
    line: int
    start: int
    end: int


def milliseconds(values):
    hours, minutes, seconds, millis = map(int, values)
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis


def blocks(lines):
    block = []
    for line, content in enumerate(lines, 1):
        if content.strip():
            block.append((line, content))
        elif block:
            yield block
            block = []
    if block:
        yield block


def read_srt(path):
    cues = {}
    # Normalize CRLF via TextIO and split only on actual file newlines.
    lines = path.read_text(encoding="utf-8-sig").split("\n")
    for block in blocks(lines):
        line, index = block[0]
        if not re.fullmatch(r"[0-9]{1,12}", index.strip()) or len(block) < 3:
            raise ValueError(f"{path}:{line}: expected a cue ID, a timing line and subtitle text")
        timing_line, timing_text = block[1]
        timing = TIMING.fullmatch(timing_text)
        if not timing:
            raise ValueError(f"{path}:{timing_line}: invalid SubRip timing")
        # Without a blank separator, a second timing line used to be consumed
        # as dialogue. This could report a pass after silently dropping a cue.
        for text_line, text in block[2:]:
            if TIMING.fullmatch(text):
                raise ValueError(f"{path}:{text_line}: unexpected timing line inside cue {index.strip()}. "
                                 "Check for a missing blank line before the next cue ID.")
        number = int(index)
        if number in cues:
            raise ValueError(f"{path}:{line}: duplicate cue ID {number}")
        start, end = milliseconds(timing.groups()[:4]), milliseconds(timing.groups()[4:])
        if end <= start:
            raise ValueError(f"{path}:{timing_line}: end must be later than start")
        cues[number] = Cue(number, line, start, end)
    if not cues:
        raise ValueError(f"{path}: no cues found")
    return cues


def timeline_findings(cues, track):
    findings = []
    high = None
    previous = None
    for cue in cues.values():
        if previous and cue.start < previous.start:
            findings.append({"kind": "out_of_order", "track": track, "cue": cue.number,
                             "line": cue.line, "other_cue": previous.number})
        previous = cue
    for cue in sorted(cues.values(), key=lambda cue: (cue.start, cue.line)):
        if high and cue.start < high.end:
            findings.append({"kind": "overlap", "track": track, "cue": cue.number, "line": cue.line,
                             "other_cue": high.number, "overlap_ms": min(cue.end, high.end) - cue.start})
        if high is None or cue.end > high.end:
            high = cue
    return findings


def compare(source, localized, tolerance, match):
    if match == "order" and len(source) != len(localized):
        raise ValueError("order pairing needs equal cue counts")
    if match == "order":
        pairs = zip(source.values(), localized.values())
    else:
        pairing_ids = sorted(source.keys() | localized.keys())
        pairs = ((source.get(number), localized.get(number)) for number in pairing_ids)
    findings = timeline_findings(source, "source") + timeline_findings(localized, "localized")
    start_deltas = []
    all_deltas = []
    for original, translated in pairs:
        if original is None:
            findings.append({"kind": "extra_cue", "cue": translated.number, "line": translated.line})
            continue
        if translated is None:
            findings.append({"kind": "missing_cue", "cue": original.number, "line": original.line})
            continue
        start_delta = translated.start - original.start
        end_delta = translated.end - original.end
        start_deltas.append(start_delta)
        all_deltas.extend((start_delta, end_delta))
        if max(abs(start_delta), abs(end_delta)) > tolerance:
            findings.append({"kind": "timing_drift", "source_cue": original.number,
                             "source_line": original.line, "localized_cue": translated.number,
                             "localized_line": translated.line, "start_delta_ms": start_delta,
                             "end_delta_ms": end_delta})
    uniform = None
    if len(start_deltas) >= 2 and len(start_deltas) == len(source) == len(localized):
        if len(set(all_deltas)) == 1:
            uniform = all_deltas[0]
    return {
        "passed": not findings,
        "pairing": match,
        "tolerance_ms": tolerance,
        "source_cues": len(source),
        "localized_cues": len(localized),
        "paired_cues": len(start_deltas),
        "median_low_start_delta_ms": median_low(start_deltas) if start_deltas else None,
        "uniform_shift_ms": uniform,
        "findings": findings,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("localized", type=Path)
    parser.add_argument("--tolerance-ms", type=int, default=80)
    parser.add_argument("--match", choices=("id", "order"), default="id")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    if args.tolerance_ms < 0:
        parser.error("tolerance must be nonnegative")
    try:
        report = compare(read_srt(args.source), read_srt(args.localized), args.tolerance_ms, args.match)
    except (OSError, ValueError) as exc:
        print(f"subtitle-bridge: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['paired_cues']} paired cues | {len(report['findings'])} findings")
        if report["uniform_shift_ms"] is not None:
            print(f"Uniform boundary shift: {report['uniform_shift_ms']:+d} ms")
        for item in report["findings"]:
            if item["kind"] == "timing_drift":
                print(f"source cue {item['source_cue']} (line {item['source_line']}) -> "
                      f"localized cue {item['localized_cue']} (line {item['localized_line']}): "
                      f"start {item['start_delta_ms']:+d} ms, end {item['end_delta_ms']:+d} ms")
            else:
                track = item.get("track") or ("source" if item["kind"] == "missing_cue" else "localized")
                kind = item["kind"].replace("_", " ")
                other = f" with cue {item['other_cue']}" if "other_cue" in item else ""
                duration = f" ({item['overlap_ms']} ms)" if "overlap_ms" in item else ""
                print(f"{track} cue {item['cue']} (line {item['line']}): {kind}{other}{duration}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
