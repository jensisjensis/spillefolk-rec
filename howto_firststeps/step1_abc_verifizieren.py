#!/usr/bin/env python3
"""Vergleicht Audiveris-ABC und MIDI-ABC und erzeugt bereinigte ABC-Dateien.

Benötigt im selben Verzeichnis:
  - pdf_midi_auswertung.py
  - midis_zu_abc.sh
  - meter_rules.py

Die verifizierten Tunes werden in alle_verifizierten.abc gesammelt.
Verzierungen und ABC-Zeilenumbruchmarker ($) werden aus der Ausgabe entfernt.
Bereits abgeschlossene Tunes bleiben auch bei einem Abbruch mit Strg+C erhalten.
"""

import argparse
import os
import re
import shutil
import sys
import tempfile
import traceback
from difflib import SequenceMatcher
from fractions import Fraction
from pathlib import Path

import pdf_midi_auswertung as pipeline


NOTE_ATOM_RE = re.compile(
    r"(?P<note>[_^=]{0,2}[A-Ga-g][,']*)"
    r"(?P<duration>\d+(?:/\d*)?|/\d*)?"
)

BAR_RE = re.compile(
    r"::|:\|\s*[12]?|\|:\s*[12]?|\|\]\s*[12]?|\|\||\[\||\|\s*[12]?"
)

CHORD_OR_NOTE_RE = re.compile(
    r"(?P<chord>\[(?![A-Za-z]\s*:)[^\]]+\]"
    r"(?:\d+(?:/\d*)?|/\d*)?)"
    r"|(?P<note>[_^=]{0,2}[A-Ga-g][,']*"
    r"(?:\d+(?:/\d*)?|/\d*)?)"
)

MAJOR_SIGNATURES = {
    "C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5,
    "F#": 6, "C#": 7, "F": -1, "Bb": -2, "Eb": -3,
    "Ab": -4, "Db": -5, "Gb": -6, "Cb": -7,
}
MINOR_SIGNATURES = {
    "A": 0, "E": 1, "B": 2, "F#": 3, "C#": 4, "G#": 5,
    "D#": 6, "A#": 7, "D": -1, "G": -2, "C": -3,
    "F": -4, "Bb": -5, "Eb": -6, "Ab": -7,
}
SHARP_ORDER = ("F", "C", "G", "D", "A", "E", "B")
FLAT_ORDER = ("B", "E", "A", "D", "G", "C", "F")
NATURAL_SEMITONES = {
    "C": 0, "D": 2, "E": 4, "F": 5,
    "G": 7, "A": 9, "B": 11,
}


def read_length_field(abc_text, default="1/8"):
    """L:-Feld als Fraction zurückgeben."""
    match = re.search(r"(?m)^\s*L\s*:\s*(\d+)\s*/\s*(\d+)", abc_text)
    if match:
        return Fraction(int(match.group(1)), int(match.group(2)))

    match = re.fullmatch(r"\s*(\d+)\s*/\s*(\d+)\s*", default)
    if match:
        return Fraction(int(match.group(1)), int(match.group(2)))

    return Fraction(1, 8)


def note_duration(length_text):
    """ABC-Längenmultiplikator relativ zu L:."""
    if not length_text:
        return Fraction(1, 1)

    if "/" not in length_text:
        return Fraction(int(length_text), 1)

    numerator, denominator = length_text.split("/", 1)
    numerator = int(numerator) if numerator else 1
    denominator = int(denominator) if denominator else 2
    return Fraction(numerator, denominator)


def header_value(abc_text, field, default=""):
    match = re.search(
        rf"(?m)^\s*{re.escape(field)}\s*:\s*([^\r\n%]*)",
        abc_text,
    )
    return match.group(1).strip() if match else default


def set_abc_title(abc_text, title):
    """Setzt den Titel in die ABC-T:-Zeile."""
    title = " ".join(str(title).split())
    lines = abc_text.splitlines()

    for index, line in enumerate(lines):
        if re.match(r"^\s*T\s*:", line):
            lines[index] = f"T:{title}"
            result = "\n".join(lines)
            return result + ("\n" if abc_text.endswith("\n") else "")

    return f"T:{title}\n{abc_text}"


def first_voice_music_with_map(abc_text):
    """Liefert die Musik der ersten Stimme samt Positionen im Originaltext."""
    lines = abc_text.splitlines(keepends=True)
    voice_labels = []

    for line in lines:
        match = re.match(r"^\s*V\s*:\s*([^\s]+)", line)
        if match:
            voice_labels.append(match.group(1))

    first_voice = voice_labels[0] if voice_labels else None
    active_voice = first_voice is None
    pieces = []
    origin_map = []
    absolute_offset = 0

    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        voice_match = re.match(r"^\s*V\s*:\s*([^\s]+)", line)

        if voice_match:
            active_voice = voice_match.group(1) == first_voice
            absolute_offset += len(raw_line)
            continue

        if not active_voice:
            absolute_offset += len(raw_line)
            continue

        stripped = line.strip()
        if not stripped or stripped.startswith("%"):
            absolute_offset += len(raw_line)
            continue

        # ABC-Kopffelder überspringen.
        if re.match(r"^\s*[A-Za-z+]\s*:", line):
            absolute_offset += len(raw_line)
            continue

        # ABC-Kommentar am Zeilenende entfernen.
        comment_index = line.find("%")
        if comment_index >= 0:
            line = line[:comment_index]

        # Zeilenfortsetzungen und $-Zeilenumbruchmarker beim Vergleich ignorieren.
        line = line.replace("\\", " ").replace("$", " ")
        pieces.append(line)
        origin_map.extend(range(absolute_offset, absolute_offset + len(line)))
        pieces.append(" ")
        origin_map.append(-1)
        absolute_offset += len(raw_line)

    music = "".join(pieces)

    # Dekorationen, Vorschlagsnoten und Text-Akkorde beim Vergleich ausblenden.
    for pattern in (r"![^!]*!", r"\{[^}]*\}", r'"[^"]*"'):
        music = re.sub(pattern, lambda match: " " * len(match.group(0)), music)

    music = re.sub(
        r"\[(?:K|M|L|Q|V|P|I|R):[^\]]*\]",
        lambda match: " " * len(match.group(0)),
        music,
    )
    return music, origin_map


def marker_matches(marker, pattern):
    return bool(marker and re.search(pattern, marker))


def split_music_into_bars(music, origin_map):
    """Zerlegt Musik in Takte."""
    bars = []
    current_start = 0
    pending_before = None

    for match in BAR_RE.finditer(music):
        segment = music[current_start:match.start()]
        marker = match.group(0).strip()

        if segment.strip():
            bars.append({
                "music": segment,
                "map": origin_map[current_start:match.start()],
                "before": pending_before,
                "after": marker,
            })
            pending_before = marker
        else:
            if bars and bars[-1]["after"] is None:
                bars[-1]["after"] = marker
            pending_before = marker

        current_start = match.end()

    tail = music[current_start:]
    if tail.strip():
        bars.append({
            "music": tail,
            "map": origin_map[current_start:],
            "before": pending_before,
            "after": None,
        })

    return bars


def plain_copy(bar):
    """Kopiert einen Takt ohne Wiederholungsmarker."""
    return {
        "music": bar["music"],
        "map": list(bar["map"]),
        "before": None,
        "after": None,
    }


def expand_repeats(bars, max_passes=20):
    """Schreibt einfache Wiederholungen und erste/zweite Endungen aus."""
    bars = [dict(bar) for bar in bars]

    for _ in range(max_passes):
        first_ending_index = next(
            (
                i for i, bar in enumerate(bars)
                if marker_matches(bar["before"], r"\|\s*1")
            ),
            None,
        )

        if first_ending_index is not None:
            open_candidates = [
                i for i in range(first_ending_index)
                if marker_matches(bars[i]["before"], r"\|:")
            ]
            repeat_start = open_candidates[-1] if open_candidates else 0

            close_index = next(
                (
                    i for i in range(first_ending_index, len(bars))
                    if marker_matches(bars[i]["after"], r":\|\s*2")
                ),
                None,
            )

            if close_index is not None:
                prefix = bars[:repeat_start]
                shared = bars[repeat_start:first_ending_index]
                first_ending = bars[first_ending_index:close_index + 1]
                suffix = bars[close_index + 1:]

                expanded = (
                    prefix
                    + [plain_copy(bar) for bar in shared]
                    + [plain_copy(bar) for bar in first_ending]
                    + [plain_copy(bar) for bar in shared]
                    + suffix
                )
                if suffix:
                    suffix_start = (
                        len(prefix) + len(shared) * 2 + len(first_ending)
                    )
                    expanded[suffix_start]["before"] = None
                bars = expanded
                continue

        open_index = next(
            (
                i for i, bar in enumerate(bars)
                if marker_matches(bar["before"], r"\|:")
            ),
            None,
        )

        if open_index is not None:
            close_index = next(
                (
                    i for i in range(open_index, len(bars))
                    if marker_matches(bar["after"], r":\|\s*$")
                    and not marker_matches(bar["after"], r":\|\s*2")
                ),
                None,
            )

            if close_index is not None:
                prefix = bars[:open_index]
                section = bars[open_index:close_index + 1]
                suffix = bars[close_index + 1:]
                bars = (
                    prefix
                    + [plain_copy(bar) for bar in section]
                    + [plain_copy(bar) for bar in section]
                    + suffix
                )
                if suffix:
                    bars[len(prefix) + len(section) * 2]["before"] = None
                continue

        double_repeat_index = next(
            (
                i for i, bar in enumerate(bars)
                if marker_matches(bar["after"], r"::")
            ),
            None,
        )

        if double_repeat_index is not None:
            prior_opens = [
                i for i in range(double_repeat_index + 1)
                if marker_matches(bars[i]["before"], r"\|:")
            ]
            repeat_start = prior_opens[-1] if prior_opens else 0
            prefix = bars[:repeat_start]
            section = bars[repeat_start:double_repeat_index + 1]
            suffix = bars[double_repeat_index + 1:]

            bars = (
                prefix
                + [plain_copy(bar) for bar in section]
                + [plain_copy(bar) for bar in section]
                + suffix
            )
            if suffix:
                bars[len(prefix) + len(section) * 2]["before"] = None
            continue

        close_index = next(
            (
                i for i, bar in enumerate(bars)
                if marker_matches(bar["after"], r":\|\s*$")
                and not marker_matches(bar["after"], r":\|\s*2")
            ),
            None,
        )

        if close_index is not None and open_index is None:
            section = bars[:close_index + 1]
            suffix = bars[close_index + 1:]
            bars = (
                [plain_copy(bar) for bar in section]
                + [plain_copy(bar) for bar in section]
                + suffix
            )
            if suffix:
                bars[len(section) * 2]["before"] = None
            continue

        break

    return bars


def key_signature_map(abc_text):
    """Ermittelt einfache Dur-/Moll-Tonartvorzeichen aus K:."""
    match = re.search(r"(?m)^\s*K\s*:\s*([^\s%]+)", abc_text)
    if not match:
        return {}

    key_text = match.group(1)
    if key_text.casefold() in {"none", "hp"}:
        return {}

    parsed = re.match(r"^([A-G])([#b]?)(.*)$", key_text, re.IGNORECASE)
    if not parsed:
        return {}

    tonic = parsed.group(1).upper() + parsed.group(2)
    mode = parsed.group(3).lower()
    is_minor = mode.startswith(("m", "min"))
    count = (
        MINOR_SIGNATURES.get(tonic, 0)
        if is_minor
        else MAJOR_SIGNATURES.get(tonic, 0)
    )

    order = SHARP_ORDER if count >= 0 else FLAT_ORDER
    alteration = 1 if count >= 0 else -1
    return {letter: alteration for letter in order[:abs(count)]}


def pitch_to_midi_number(atom, key_signature, accidental_state):
    """Wandelt ein ABC-Notenatom in eine Halbtonnummer um."""
    match = NOTE_ATOM_RE.fullmatch(atom)
    if not match:
        return None

    pitch_match = re.fullmatch(
        r"([_^=]{0,2})([A-Ga-g])([,']*)",
        match.group("note"),
    )
    if not pitch_match:
        return None

    accidental, letter, octave_marks = pitch_match.groups()
    letter_upper = letter.upper()
    octave = 5 if letter.islower() else 4
    octave += octave_marks.count("'")
    octave -= octave_marks.count(",")
    state_key = (letter_upper, octave)

    if accidental.startswith("^"):
        alteration = len(accidental)
        accidental_state[state_key] = alteration
    elif accidental.startswith("_"):
        alteration = -len(accidental)
        accidental_state[state_key] = alteration
    elif accidental.startswith("="):
        alteration = 0
        accidental_state[state_key] = alteration
    elif state_key in accidental_state:
        alteration = accidental_state[state_key]
    else:
        alteration = key_signature.get(letter_upper, 0)

    return 12 * (octave + 1) + NATURAL_SEMITONES[letter_upper] + alteration


def parse_bar_events(bar, key_signature, length_unit):
    """Liest Notenereignisse aus einem Takt."""
    events = []
    text = bar["music"]
    origin_map = bar["map"]
    accidental_state = {}
    tie_from_previous = False

    for match in CHORD_OR_NOTE_RE.finditer(text):
        token = match.group(0)
        is_chord = match.group("chord") is not None

        if is_chord:
            chord_match = re.match(
                r"^\[([^\]]+)\](\d+(?:/\d*)?|/\d*)?$",
                token,
            )
            if not chord_match:
                continue

            pitches = []
            inner_lengths = []
            for atom_match in NOTE_ATOM_RE.finditer(chord_match.group(1)):
                pitch = pitch_to_midi_number(
                    atom_match.group(0),
                    key_signature,
                    accidental_state,
                )
                if pitch is not None:
                    pitches.append(pitch)
                    inner_lengths.append(atom_match.group("duration") or "")

            if not pitches:
                continue

            duration_text = chord_match.group(2) or (
                inner_lengths[0] if inner_lengths else ""
            )
            pitch_key = tuple(sorted(pitches))
        else:
            atom_match = NOTE_ATOM_RE.fullmatch(token)
            if not atom_match:
                continue

            pitch = pitch_to_midi_number(
                token,
                key_signature,
                accidental_state,
            )
            if pitch is None:
                continue

            pitch_key = (pitch,)
            duration_text = atom_match.group("duration") or ""

        map_index = match.start()
        source_offset = (
            origin_map[map_index] if map_index < len(origin_map) else -1
        )

        events.append({
            "pitches": pitch_key,
            "duration": note_duration(duration_text) * length_unit,
            "offset": source_offset,
            "token": token,
            "tie_continuation": tie_from_previous,
        })

        tie_from_previous = bool(re.match(r"\s*-", text[match.end():]))

    return events


def linearize_abc(abc_text):
    """Liefert ausgeschriebene Takte und deren Notenereignisse."""
    music, origin_map = first_voice_music_with_map(abc_text)
    bars = expand_repeats(split_music_into_bars(music, origin_map))
    key_signature = key_signature_map(abc_text)
    length_unit = read_length_field(abc_text)

    events = []
    for bar_index, bar in enumerate(bars):
        for event in parse_bar_events(bar, key_signature, length_unit):
            event["linear_bar"] = bar_index
            events.append(event)

    return bars, events


def abc_voice_bar_counts(abc_text):
    """Zählt die notierten Takte jeder ABC-Stimme, ohne Wiederholungen aufzulösen."""
    voices = {}
    current_voice = None
    has_voice_fields = False

    for line in abc_text.splitlines():
        voice_match = re.match(r"^\s*V\s*:\s*([^\s]+)", line)

        if voice_match:
            has_voice_fields = True
            current_voice = voice_match.group(1)
            voices.setdefault(current_voice, [])
            continue

        if not line.strip() or line.lstrip().startswith("%"):
            continue

        # Kopfzeilen und Direktiven enthalten keine Musik für den Taktzähler.
        if re.match(r"^\s*[A-Za-z+]\s*:", line):
            continue
        if line.lstrip().startswith("%%"):
            continue

        if current_voice is None:
            if has_voice_fields:
                continue
            current_voice = "default"
            voices.setdefault(current_voice, [])

        music = line.split("%", 1)[0]
        voices[current_voice].append(
            music.replace("$", " ").replace("\\", " ")
        )

    counts = {}

    for voice_id, lines in voices.items():
        music = " ".join(lines)
        music = " ".join(music.split())
        counts[voice_id] = len(
            split_music_into_bars(music, list(range(len(music))))
        )

    return counts


def strip_leading_rests(music):
    """Entfernt Pausen am Anfang einer Musikzeile."""
    rest_pattern = re.compile(
        r"^(?:\s*(?:z|x|Z|y)(?:\d+(?:/\d*)?|/\d*)?)+\s*"
    )
    previous = None
    while previous != music:
        previous = music
        music = rest_pattern.sub("", music)
    return music


def make_linearized_abc(source_abc, bars, title, strip_initial_silence=False):
    """Erzeugt eine linearisierte ABC-Zwischenfassung für den Vergleich."""
    music = " | ".join(" ".join(bar["music"].split()) for bar in bars)
    if strip_initial_silence:
        music = strip_leading_rests(music)

    return (
        "X:1\n"
        f"T:{' '.join(str(title).split())}\n"
        f"M:{header_value(source_abc, 'M', '4/4')}\n"
        f"L:{header_value(source_abc, 'L', '1/8')}\n"
        f"K:{header_value(source_abc, 'K', 'C')}\n"
        f"{music.strip()}\n"
    )


def alignment_repair(score_abc, midi_abc, title):
    """Vergleicht ABCs und wechselt bei fehlerhafter Mehrstimmigkeit zum MIDI-ABC."""
    score_bars, score_events_all = linearize_abc(score_abc)
    midi_bars, midi_events_all = linearize_abc(midi_abc)

    score_events = [
        event for event in score_events_all
        if not event["tie_continuation"]
    ]
    midi_events = [
        event for event in midi_events_all
        if not event["tie_continuation"]
        and event["duration"] > Fraction(1, 32)
    ]

    if not score_events or not midi_events:
        similarity = None
        matched_score_count = 0
    else:
        matcher = SequenceMatcher(
            None,
            [event["pitches"] for event in score_events],
            [event["pitches"] for event in midi_events],
            autojunk=False,
        )
        similarity = matcher.ratio()
        matched_score_count = sum(
            block.size for block in matcher.get_matching_blocks()
        )

    score_voice_counts = abc_voice_bar_counts(score_abc)
    midi_voice_counts = abc_voice_bar_counts(midi_abc)

    is_multivoice_score = len(score_voice_counts) > 1

    # Prüft, ob die Stimmen der Audiveris-Partitur intern dieselbe Taktzahl haben.
    inconsistent_score_voice_bars = (
        is_multivoice_score
        and len(set(score_voice_counts.values())) > 1
    )

    # Die erste Score-Stimme und das MIDI-ABC sollten dieselbe ausgeschriebene
    # Taktzahl haben. Die Anzahl der Stimmen selbst muss dabei nicht gleich sein.
    linearized_bar_mismatch = len(score_bars) != len(midi_bars)
    low_similarity = similarity is None or similarity < 0.35

    use_midi_fallback = (
        is_multivoice_score
        and (
            inconsistent_score_voice_bars
            or linearized_bar_mismatch
            or low_similarity
        )
    )

    if use_midi_fallback:
        output_abc = set_abc_title(midi_abc, title)
        reason = (
            "Mehrstimmige Audiveris-Partitur auffällig "
            "(Taktzahlen oder Notenvergleich); MIDI-ABC als Fallback verwendet."
        )
    else:
        output_abc = score_abc
        reason = "Audiveris-ABC verwendet; keine Fallback-Bedingung ausgelöst."

    result = {
        "similarity": similarity,
        "inserted": 0,
        "score_only": max(0, len(score_events) - matched_score_count),
        "score_bars": len(score_bars),
        "midi_bars": len(midi_bars),
        "score_events": len(score_events),
        "midi_events": len(midi_events),
        "score_voice_bars": score_voice_counts,
        "midi_voice_bars": midi_voice_counts,
        "fallback": use_midi_fallback,
        "reason": reason,
    }

    return output_abc, result, score_bars, midi_bars


def valid_abc(path):
    if not path.is_file() or path.stat().st_size == 0:
        return False

    text = path.read_text(encoding="utf-8", errors="replace")
    _bars, events = linearize_abc(text)
    return bool(re.search(r"(?m)^\s*K\s*:", text)) and bool(events)


def get_score_abc(key, tune_dir, args):
    """Verwendet vorhandenes Score-ABC oder erzeugt es neu aus dem PDF."""
    score_path = tune_dir / "score.abc"

    if valid_abc(score_path) and not args.force:
        return score_path.read_text(encoding="utf-8", errors="replace"), "Cache"

    pdf_path, pdf_status = pipeline.download_pdf(
        key,
        args.work_dir / "pdf",
    )
    stage_dir = tune_dir / "score_stage"

    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True)

    try:
        audiveris_dir, _ = pipeline.run_audiveris(
            pdf_path,
            stage_dir,
            args.audiveris,
        )
        xml_path, _ = pipeline.extract_musicxml(audiveris_dir, stage_dir)
        score_abc, _ = pipeline.run_xml2abc(
            xml_path,
            stage_dir,
            args.xml2abc,
        )

        if not score_abc.strip() or not linearize_abc(score_abc)[1]:
            raise RuntimeError("xml2abc lieferte kein auswertbares ABC.")

        pipeline.write_text(score_path, score_abc.rstrip() + "\n")
        return score_abc, f"Neu konvertiert ({pdf_status})"
    finally:
        if pdf_path.exists():
            pdf_path.unlink()
        if stage_dir.exists():
            shutil.rmtree(stage_dir)


def load_midi_abc(key, tune_dir, args, script_dir):
    """Verwendet MIDI-ABC-Cache oder startet das MIDI-Skript."""
    midi_path = tune_dir / "midi.raw.abc"

    if midi_path.is_file() and not args.force:
        cached = midi_path.read_text(encoding="utf-8", errors="replace")
        if linearize_abc(cached)[1]:
            return cached, "Cache"

    report, error = pipeline.run_midi_pipeline(
        key=key,
        midi_dir=args.midi_dir,
        midi_script=args.midi_script,
        work_dir=tune_dir,
        script_dir=script_dir,
    )
    if error:
        raise RuntimeError(error)

    midi_abc = pipeline.extract_midi_abc(report)
    if not linearize_abc(midi_abc)[1]:
        raise RuntimeError("Das MIDI-Skript lieferte kein auswertbares ABC.")

    pipeline.write_text(midi_path, midi_abc.rstrip() + "\n")
    return midi_abc, "Neu erzeugt"


def midi_only_fallback(midi_abc, title, score_error):
    """Verwendet MIDI-ABC, wenn kein Score-ABC verfügbar ist."""
    midi_abc = set_abc_title(midi_abc, title)
    midi_bars, midi_events_all = linearize_abc(midi_abc)

    midi_events = [
        event for event in midi_events_all
        if not event["tie_continuation"]
        and event["duration"] > Fraction(1, 32)
    ]

    error_summary = " ".join(str(score_error).split())
    reason = (
        f"Score-ABC nicht verfügbar ({error_summary}); "
        "MIDI-ABC als Fallback verwendet."
    )

    result = {
        "similarity": None,
        "inserted": 0,
        "score_only": 0,
        "score_bars": 0,
        "midi_bars": len(midi_bars),
        "score_events": 0,
        "midi_events": len(midi_events),
        "score_voice_bars": {},
        "midi_voice_bars": abc_voice_bar_counts(midi_abc),
        "fallback": True,
        "reason": reason,
    }

    return midi_abc, result, [], midi_bars


def score_only_fallback(score_abc, title, midi_error):
    """Verwendet Score-ABC, wenn kein MIDI-ABC verfügbar ist."""
    score_abc = set_abc_title(score_abc, title)
    score_bars, score_events_all = linearize_abc(score_abc)

    score_events = [
        event for event in score_events_all
        if not event["tie_continuation"]
    ]

    error_summary = " ".join(str(midi_error).split())
    reason = (
        f"MIDI-ABC nicht verfügbar ({error_summary}); "
        "Audiveris-ABC ohne MIDI-Vergleich verwendet."
    )

    result = {
        "similarity": None,
        "inserted": 0,
        "score_only": len(score_events),
        "score_bars": len(score_bars),
        "midi_bars": 0,
        "score_events": len(score_events),
        "midi_events": 0,
        "score_voice_bars": abc_voice_bar_counts(score_abc),
        "midi_voice_bars": {},
        "fallback": False,
        "reason": reason,
    }

    return score_abc, result, score_bars, []


def strip_abc_ornaments_from_music_line(line):
    """Entfernt Verzierungen, Betonungsmarker, fehlerhafte Notenpunkte und $."""
    if not line.strip() or line.lstrip().startswith("%"):
        return line

    # ABC-Kopffelder wie T:, K:, M: und I: unverändert lassen.
    if re.match(r"^\s*[A-Za-z+]\s*:", line):
        return line

    music, separator, comment = line.partition("%")

    # ABC-Zeilenumbruchmarker entfernen.
    music = music.replace("$", "")

    # Vorschlagsnoten / Gracenotes entfernen, z. B. {/^C} oder {/e}.
    music = re.sub(r"\{[^{}]*\}", "", music)

    # Ausgeschriebene Dekorationen entfernen, z. B. !fermata! oder !accent!.
    music = re.sub(r"![^!]*!", "", music)

    # Ältere Schreibweise für ausgeschriebene Dekorationen.
    music = re.sub(r"\+[^+]*\+", "", music)

    # ABC-Kurzformen für Verzierungen und Spielanweisungen.
    music = re.sub(
        r"(?<![A-Za-z])(?:H|L|M|O|P|S|T|u|v|~)(?![A-Za-z])",
        "",
        music,
    )

    # P-Verzierungsmarker direkt vor einer Note entfernen, z. B. (PF/E/).
    music = re.sub(r"(?<![A-Za-z])P(?=[_^=]?[A-Ga-g])", "", music)

    # Betonungszeichen direkt vor einer Klammergruppe entfernen, z. B. G/>(B.
    # Ein rhythmisches > zwischen Noten, etwa A>B, bleibt erhalten.
    music = re.sub(r">(?=\s*\()", "", music)

    # Fehlerhafte Punkte unmittelbar vor einer Note entfernen,
    # auch in Folgen wie .B oder A/.B.
    music = re.sub(r"\.(?=[_^=]?[A-Ga-g])", "", music)

    return music + (separator + comment if separator else "")


def clean_abc_tune(abc_text, key=None):
    """Bereinigt einen Tune und setzt genau ein I:<key> unter X:."""
    lines = abc_text.splitlines()

    old_comment_key = None
    for line in lines:
        match = re.match(r"^\s*%\s*KEY:\s*([A-Za-z0-9_-]+)\s*$", line)
        if match:
            old_comment_key = match.group(1)
            break

    if key is None:
        key = old_comment_key

    if key is None:
        for line in lines:
            match = re.match(
                r"^\s*I\s*:\s*KEY\s*:\s*([A-Za-z0-9_-]+)\s*$",
                line,
                re.IGNORECASE,
            )
            if match:
                key = match.group(1)
                break

    cleaned = []
    for line in lines:
        if re.match(r"^\s*%\s*KEY\s*:", line, re.IGNORECASE):
            continue

        if re.match(r"^\s*I\s*:\s*KEY\s*:", line, re.IGNORECASE):
            continue

        if re.match(r"^\s*I\s*:\s*linebreak\b", line, re.IGNORECASE):
            continue

        # Endständige Taktzahlen wie %7 oder %10 entfernen.
        line = re.sub(r"\s*%\s*\d+\s*$", "", line)

        # Verzierungen und $-Marker in Musikzeilen entfernen.
        line = strip_abc_ornaments_from_music_line(line)
        cleaned.append(line)

    # V:-Felder nur bei genau einer Stimme entfernen.
    voice_ids = []
    for line in cleaned:
        match = re.match(r"^\s*V\s*:\s*([^\s]+)", line)
        if match and match.group(1) not in voice_ids:
            voice_ids.append(match.group(1))

    if len(voice_ids) <= 1:
        cleaned = [
            line for line in cleaned
            if not re.match(r"^\s*V\s*:", line)
        ]

    while cleaned and (
        not cleaned[0].strip()
        or cleaned[0].lstrip().startswith("%")
    ):
        cleaned.pop(0)

    x_index = next(
        (i for i, line in enumerate(cleaned) if re.match(r"^\s*X\s*:", line)),
        None,
    )

    if x_index is not None and key:
        cleaned = [
            line for line in cleaned
            if not re.match(r"^\s*I\s*:\s*[A-Za-z0-9_-]+\s*$", line)
        ]
        x_index = next(
            i for i, line in enumerate(cleaned)
            if re.match(r"^\s*X\s*:", line)
        )
        cleaned.insert(x_index + 1, f"I:{key}")

    return "\n".join(cleaned).rstrip() + "\n"


def add_verification_comments(
    abc_text,
    key,
    title,
    score_status,
    midi_status,
    result,
):
    """Gibt den bereinigten Tune ohne zusätzliche Prüfkommentare zurück."""
    return clean_abc_tune(abc_text, key=key)


def split_master_tunes(master_text):
    """Zerlegt eine Gesamtausgabe anhand der X:-Felder in einzelne Tunes."""
    tunes = []
    current = []

    for line in master_text.splitlines():
        if re.match(r"^\s*X\s*:", line):
            if current:
                tunes.append("\n".join(current).strip())
            current = [line]
        elif current:
            current.append(line)

    if current:
        tunes.append("\n".join(current).strip())

    return tunes


def master_keys(master_text):
    """Ermittelt Keys in der Gesamtausgabe, auch aus älteren Formaten."""
    keys = set()

    for tune in split_master_tunes(master_text):
        for line in tune.splitlines():
            match = re.match(
                r"^\s*I\s*:\s*([A-Za-z0-9_-]+)\s*$",
                line,
            )
            if match and match.group(1).lower() != "linebreak":
                keys.add(match.group(1))
                break

            match = re.match(
                r"^\s*I\s*:\s*KEY\s*:\s*([A-Za-z0-9_-]+)\s*$",
                line,
                re.IGNORECASE,
            )
            if match:
                keys.add(match.group(1))
                break

            match = re.match(r"^\s*%\s*KEY:\s*([A-Za-z0-9_-]+)\s*$", line)
            if match:
                keys.add(match.group(1))
                break

    return keys


def normalize_master_output(text):
    """Bereinigt alle Tunes in der Gesamtausgabe."""
    cleaned_tunes = []

    for tune in split_master_tunes(text):
        tune_key = None

        for line in tune.splitlines():
            match = re.match(
                r"^\s*I\s*:\s*KEY\s*:\s*([A-Za-z0-9_-]+)\s*$",
                line,
                re.IGNORECASE,
            )
            if match:
                tune_key = match.group(1)
                break

            match = re.match(
                r"^\s*I\s*:\s*([A-Za-z0-9_-]+)\s*$",
                line,
            )
            if match and match.group(1).lower() != "linebreak":
                tune_key = match.group(1)
                break

            match = re.match(r"^\s*%\s*KEY:\s*([A-Za-z0-9_-]+)\s*$", line)
            if match:
                tune_key = match.group(1)
                break

        cleaned = clean_abc_tune(tune, key=tune_key)
        if cleaned.strip():
            cleaned_tunes.append(cleaned.rstrip())

    return "\n\n".join(cleaned_tunes) + ("\n" if cleaned_tunes else "")


def write_text_atomically(path, text):
    """Schreibt Text per temporärer Datei und atomarem Ersetzen."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
        text=True,
    )

    try:
        with os.fdopen(
            file_descriptor,
            "w",
            encoding="utf-8",
            newline="\n",
        ) as output:
            output.write(text)
            output.flush()
            os.fsync(output.fileno())

        if path.exists():
            os.chmod(temporary_name, path.stat().st_mode)

        os.replace(temporary_name, path)

        # Synchronisiert die Verzeichnisänderung, soweit das System es unterstützt.
        try:
            directory_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass

    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def initialize_master(master_path, work_dir):
    """Erstellt oder bereinigt die Gesamtausgabe atomar."""
    master_path.parent.mkdir(parents=True, exist_ok=True)

    if master_path.exists() and master_path.stat().st_size > 0:
        current = master_path.read_text(encoding="utf-8", errors="replace")
        cleaned = normalize_master_output(current)
        if cleaned != current:
            write_text_atomically(master_path, cleaned)
        return

    blocks = []
    if not master_path.exists():
        for path in sorted(work_dir.glob("*/verified.abc")):
            text = path.read_text(encoding="utf-8", errors="replace")
            cleaned = normalize_master_output(text).strip()
            if cleaned:
                blocks.append(cleaned)

    content = "\n\n".join(blocks)
    write_text_atomically(
        master_path,
        content + ("\n" if content else ""),
    )


def append_master(master_path, verified_text):
    """Hängt einen Tune atomar an, sofern sein Key noch nicht enthalten ist."""
    if master_path.exists():
        current = master_path.read_text(encoding="utf-8", errors="replace")
    else:
        current = ""

    cleaned_text = clean_abc_tune(verified_text)

    match = re.search(
        r"(?m)^\s*I\s*:\s*([A-Za-z0-9_-]+)\s*$",
        cleaned_text,
    )
    if not match or match.group(1).lower() == "linebreak":
        raise RuntimeError("Verifizierte ABC-Datei enthält kein I:<key>-Feld.")

    if match.group(1) in master_keys(current):
        return False

    if current and not current.endswith("\n"):
        current += "\n"
    if current.strip():
        current += "\n"

    new_content = current + cleaned_text.rstrip() + "\n"
    write_text_atomically(master_path, new_content)
    return True


def main():
    script_dir = Path(__file__).resolve().parent

    parser = argparse.ArgumentParser(
        description=(
            "Vergleicht Score-ABC mit MIDI-ABC und erstellt bereinigte "
            "verifizierte ABC-Dateien."
        )
    )
    parser.add_argument(
        "--keys",
        help="Kommagetrennte Tune-Keys, z. B. en-bjzzrnen",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximale Anzahl Tunes; ohne Angabe werden alle verarbeitet",
    )
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="Einträge ab Engelsk überspringen",
    )
    parser.add_argument(
        "--audiveris",
        type=Path,
        default=pipeline.DEFAULT_AUDIVERIS,
    )
    parser.add_argument(
        "--xml2abc",
        type=Path,
        default=pipeline.DEFAULT_XML2ABC,
    )
    parser.add_argument(
        "--midi-script",
        type=Path,
        default=script_dir / "midis_zu_abc.sh",
    )
    parser.add_argument(
        "--midi-dir",
        type=Path,
        default=script_dir / "midis",
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=script_dir / "verifizierte_arbeitsdateien",
    )
    parser.add_argument(
        "--all-output",
        type=Path,
        default=script_dir / "alle_verifizierten.abc",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Score- und MIDI-ABC trotz Cache neu erzeugen.",
    )
    args = parser.parse_args()

    for name in (
        "audiveris",
        "xml2abc",
        "midi_script",
        "midi_dir",
        "work_dir",
        "all_output",
    ):
        value = getattr(args, name)
        setattr(args, name, value.expanduser().resolve())

    if args.limit is not None and args.limit < 1:
        parser.error("--limit muss mindestens 1 sein.")
    if args.offset < 0:
        parser.error("--offset darf nicht negativ sein.")
    if not args.audiveris.is_file():
        parser.error(f"Audiveris nicht gefunden: {args.audiveris}")
    if not args.xml2abc.is_file():
        parser.error(f"xml2abc.py nicht gefunden: {args.xml2abc}")
    if not args.midi_script.is_file():
        parser.error(f"MIDI-Skript nicht gefunden: {args.midi_script}")
    if not args.midi_dir.is_dir():
        parser.error(f"MIDI-Verzeichnis nicht gefunden: {args.midi_dir}")

    args.work_dir.mkdir(parents=True, exist_ok=True)
    initialize_master(args.all_output, args.work_dir)

    try:
        entries = pipeline.fetch_tune_list()
    except Exception as error:
        print(
            f"[FEHLER] Spillefolk-Liste nicht erreichbar: {error}",
            file=sys.stderr,
        )
        return 1

    if args.keys:
        by_key = {entry[0]: entry for entry in entries}
        requested = [
            key.strip()
            for key in args.keys.split(",")
            if key.strip()
        ]
        missing = [key for key in requested if key not in by_key]
        if missing:
            parser.error("Keys nicht gefunden: " + ", ".join(missing))
        selected = [by_key[key] for key in requested]
    else:
        end = None if args.limit is None else args.offset + args.limit
        selected = entries[args.offset:end]

    if not selected:
        print("[FEHLER] Keine passenden Keys gefunden.", file=sys.stderr)
        return 1

    failures = 0

    for number, (key, title, _category) in enumerate(selected, start=1):
        tune_dir = args.work_dir / key
        tune_dir.mkdir(parents=True, exist_ok=True)
        verified_path = tune_dir / "verified.abc"

        current_master = args.all_output.read_text(
            encoding="utf-8",
            errors="replace",
        )
        if key in master_keys(current_master) and not args.force:
            print(
                f"[{number}/{len(selected)}] {key}: "
                "bereits in Gesamtausgabe, übersprungen"
            )
            continue

        print(f"[{number}/{len(selected)}] {key} — {title}", flush=True)

        try:
            score_error = None

            try:
                score_abc, score_status = get_score_abc(
                    key,
                    tune_dir,
                    args,
                )
            except Exception as error:
                score_error = error
                score_abc = ""
                score_status = f"Fehlgeschlagen: {error}"

            try:
                midi_abc, midi_status = load_midi_abc(
                    key,
                    tune_dir,
                    args,
                    script_dir,
                )
            except Exception as midi_error:
                if not score_abc:
                    raise RuntimeError(
                        "Weder Score-ABC noch MIDI-ABC verfügbar. "
                        f"Score-Fehler: {score_error}; "
                        f"MIDI-Fehler: {midi_error}"
                    ) from midi_error

                midi_abc = ""
                midi_status = f"Fehlgeschlagen: {midi_error}"
                repaired, result, score_bars, midi_bars = score_only_fallback(
                    score_abc,
                    title,
                    midi_error,
                )
            else:
                if score_abc:
                    score_abc = set_abc_title(score_abc, title)

                    repaired, result, score_bars, midi_bars = alignment_repair(
                        score_abc,
                        midi_abc,
                        title,
                    )
                else:
                    repaired, result, score_bars, midi_bars = midi_only_fallback(
                        midi_abc,
                        title,
                        score_error,
                    )

            score_linear = make_linearized_abc(
                score_abc,
                score_bars,
                title,
            )
            midi_linear = make_linearized_abc(
                midi_abc,
                midi_bars,
                title,
                strip_initial_silence=True,
            )

            pipeline.write_text(
                tune_dir / "score.linearized.abc",
                score_linear,
            )
            pipeline.write_text(
                tune_dir / "midi.linearized.abc",
                midi_linear,
            )

            verified = add_verification_comments(
                repaired,
                key,
                title,
                score_status,
                midi_status,
                result,
            )
            pipeline.write_text(verified_path, verified)

            appended = append_master(args.all_output, verified)
            status = (
                "an Gesamtausgabe angehängt"
                if appended
                else "bereits in Gesamtausgabe"
            )

            similarity = result["similarity"]
            similarity_text = (
                "n/a" if similarity is None else f"{similarity:.1%}"
            )
            output_source = (
                "MIDI-ABC-Fallback"
                if result["fallback"]
                else "Audiveris-ABC"
            )

            print(
                f"  Ausgabe: {output_source}; "
                f"Ähnlichkeit {similarity_text}; "
                f"{result['score_events']} Score-Noten / "
                f"{result['midi_events']} MIDI-Noten; "
                f"{result['reason']}; {status}"
            )
            print(f"  Verifiziert: {verified_path}")
            print(f"  Gesamtausgabe: {args.all_output}")

        except Exception as error:
            failures += 1
            print(f"  [FEHLER] {error}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)

    print(f"Gesamtausgabe: {args.all_output}")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print(
            "\n[ABBRUCH] Durch Strg+C beendet. "
            "Bereits abgeschlossene Tunes bleiben in "
            "alle_verifizierten.abc."
        )
        raise SystemExit(130)
