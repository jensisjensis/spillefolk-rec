#!/usr/bin/env python3

import argparse
import math
import re
import subprocess
import sys
from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

from meter_rules import get_target_meter, normalize


LIST_URL = "https://www.spillefolk.dk/nodesamling/listnode.php"
MIDI_DIR = Path("midis")
OUTPUT_FILE = Path("spillefolk.abc")

MAX_BARS_PER_LINE = 9
MAX_CANDIDATE_LENGTH = 12
MAX_REPORTED_CANDIDATES = 12
MIN_CANDIDATE_SIMILARITY = 0.72
MIN_SINGLE_BAR_SIMILARITY = 0.35
MIN_SHARED_ENDING_SIMILARITY = 0.90
MIN_ENDING_DIFFERENCE = 0.02


REFERENCE_SUMMARIES = {
    "en-bjzzrke": [
        "% Notierte Partitur-Takte: 17",
        "% Teil 1: 8 notierte Takte (endet mit ::, Wiederholungsgrenze).",
        "% Teil 2: Takte 9–15 (7 gemeinsame Takte).",
        "% 1. Endung: Takt 16.",
        "% 2. Endung: Takt 17.",
        "% Form: Teil 1 wird wiederholt; Teil 2 wiederholt die gemeinsamen "
        "Takte vor den unterschiedlichen Endungen.",
    ],
    "tr-gamlem": [
        "% Notierte Partitur-Takte: 17",
        "% Teil 1: 8 notierte Takte (endet mit ::, Wiederholungsgrenze).",
        "% Teil 2: Takte 9–15 (7 gemeinsame Takte).",
        "% 1. Endung: Takt 16.",
        "% 2. Endung: Takt 17.",
        "% Form: Teil 1 wird wiederholt; Teil 2 wiederholt die gemeinsamen "
        "Takte vor den unterschiedlichen Endungen.",
    ],
}


class NodeParser(HTMLParser):
    """Liest Kategorien, Titel und Tune-Keys aus der Node-Liste."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.category = ""
        self.in_heading = False
        self.heading_text = []
        self.in_anchor = False
        self.href = ""
        self.anchor_text = []
        self.entries = []
        self.seen_keys = set()
        self.after_engelsk = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()

        if tag in ("h2", "h3", "h4"):
            self.in_heading = True
            self.heading_text = []
        elif tag == "a":
            self.in_anchor = True
            self.href = dict(attrs).get("href", "")
            self.anchor_text = []

    def handle_data(self, data):
        text = " ".join(data.split())
        if not text:
            return

        if self.in_heading:
            self.heading_text.append(text)
        if self.in_anchor:
            self.anchor_text.append(text)

    def handle_endtag(self, tag):
        tag = tag.lower()

        if tag in ("h2", "h3", "h4") and self.in_heading:
            heading = " ".join(self.heading_text).strip()
            if heading:
                self.category = heading
                if normalize(heading) == normalize("Engelsk"):
                    self.after_engelsk = True

            self.in_heading = False
            self.heading_text = []
            return

        if tag != "a" or not self.in_anchor:
            return

        title = " ".join(self.anchor_text).strip()
        query = parse_qs(urlsplit(self.href).query)

        if self.after_engelsk:
            for key in query.get("key", []):
                if (
                    re.fullmatch(r"[A-Za-z0-9_-]+", key)
                    and key not in self.seen_keys
                    and self.category
                ):
                    self.entries.append((key, title, self.category))
                    self.seen_keys.add(key)

        self.in_anchor = False
        self.href = ""
        self.anchor_text = []


def fetch_list(url):
    request = Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; MidiToABC/1.0)"},
    )
    with urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8", errors="replace")


def split_header_and_voices(abc_text):
    lines = abc_text.splitlines()
    first_voice = next(
        (i for i, line in enumerate(lines) if line.strip().startswith("V:")),
        None,
    )

    if first_voice is None:
        header = [
            line.rstrip()
            for line in lines
            if not line.startswith(("X:", "T:", "I:"))
        ]
        return header, [{
            "label": "V:1",
            "directives": [],
            "music_lines": [],
        }]

    header = [
        line.rstrip()
        for line in lines[:first_voice]
        if not line.startswith(("X:", "T:", "I:"))
    ]

    voices = []
    current = None

    for original_line in lines[first_voice:]:
        line = original_line.replace("\\", " ").strip()
        if not line:
            continue

        if line.startswith("V:"):
            if current is not None:
                voices.append(current)

            current = {
                "label": line,
                "directives": [],
                "music_lines": [],
            }
            continue

        if current is None:
            continue

        if line.startswith("%%"):
            current["directives"].append(line)
        else:
            current["music_lines"].append(line)

    if current is not None:
        voices.append(current)

    return header, voices


def get_initial_meter(header):
    for line in header:
        match = re.match(r"^\s*M:\s*(.*?)\s*$", line)
        if match:
            return match.group(1)
    return None


def preserve_output_length(header):
    """Behält L: aus midi2abc bei oder ergänzt L:1/16."""
    if any(re.match(r"^\s*L\s*:", line) for line in header):
        return header

    result = list(header)
    insert_at = len(result)

    for index, line in enumerate(result):
        if re.match(r"^\s*(Q|K)\s*:", line):
            insert_at = index
            break

    result.insert(insert_at, "L:1/16")
    return result


MIDI_TOKEN_RE = re.compile(
    r"(\[M\s*:\s*[^\]]+\]|"
    r"K\s*:\s*[^\s|]+|"
    r"::|:\|\s*[12]?|\|]\s*[12]?|\|:|\|\||\[\||\|[12]?|\|)"
)


def parse_midi_music(music_lines):
    """
    Trennt MIDI-ABC in Takte und erfasst Takt- sowie Schlüsselwechsel.

    Schlüsselwechsel werden als eigene Felder gespeichert, nicht als
    Bestandteil eines Taktes. Rückgabe: Takte, Taktwechsel, Schlüsselwechsel.
    """
    cleaned_lines = []

    for line in music_lines:
        line = line.split("%", 1)[0]
        cleaned_lines.append(line.replace("\\", " "))

    text = " ".join(cleaned_lines)
    text = " ".join(text.split())

    if not text:
        return [], {}, {}

    bars = []
    meter_changes = []
    key_changes = {}
    current = []

    def flush():
        nonlocal current
        content = " ".join(" ".join(current).split()).strip()
        if content:
            bars.append(content)
        current = []

    position = 0

    for match in MIDI_TOKEN_RE.finditer(text):
        before = text[position:match.start()].strip()
        if before:
            current.append(before)

        token = match.group(0).strip()
        meter_match = re.fullmatch(r"\[M\s*:\s*([^\]]+)\]", token, re.I)
        key_match = re.fullmatch(r"K\s*:\s*([^\s|]+)", token, re.I)

        if meter_match:
            flush()
            meter_changes.append(
                (len(bars), " ".join(meter_match.group(1).split()))
            )
        elif key_match:
            # Schlüsselwechsel gilt ab dem folgenden Takt.
            key_changes.setdefault(len(bars), []).append(key_match.group(1))
        else:
            flush()

        position = match.end()

    remainder = text[position:].strip()
    if remainder:
        current.append(remainder)
    flush()

    changes = {
        index: meter
        for index, meter in meter_changes
        if index < len(bars)
    }
    return bars, changes, key_changes


def normalize_bar_for_comparison(bar):
    """Entfernt ABC-Felder und vereinheitlicht Akkorde für den Vergleich."""
    text = re.sub(r"%.*$", "", bar)
    text = re.sub(
        r"(?<!\S)(?:K|M|L|Q|P|V|I|X|T)\s*:\s*[^\s|]+",
        " ",
        text,
    )
    text = " ".join(text.split()).strip()
    text = re.sub(
        r"\[([^\]]+)\]",
        lambda match: "[" + "".join(sorted(match.group(1))) + "]",
        text,
    )
    return text


def is_silence_bar(bar):
    """Erkennt reine ABC-Ruhetakte wie z6."""
    text = normalize_bar_for_comparison(bar)
    return bool(re.fullmatch(r"(?:z|x|Z)\d*(?:\s+(?:z|x|Z)\d*)*", text))


def signatures_for_bars(voices, initial_meter):
    lengths = {len(voice["bars"]) for voice in voices}

    if not lengths:
        return None, "Keine Stimmen gefunden."

    if len(lengths) != 1:
        return None, "Stimmen haben unterschiedliche Taktzahlen."

    count = lengths.pop()
    changes = {}

    for voice in voices:
        for index, meter in sorted(voice["meter_changes"].items()):
            changes.setdefault(index, meter)

    current_meter = initial_meter
    meter_by_bar = []

    for index in range(count):
        if index in changes:
            current_meter = changes[index]
        meter_by_bar.append(current_meter or "?")

    signatures = [
        (
            meter_by_bar[index],
            tuple(
                normalize_bar_for_comparison(voice["bars"][index])
                for voice in voices
            ),
        )
        for index in range(count)
    ]

    return signatures, None


def bar_similarity(left, right):
    """Vergleicht zwei Takte über alle Stimmen."""
    if left[0] != right[0] or len(left[1]) != len(right[1]):
        return 0.0

    scores = []

    for a, b in zip(left[1], right[1]):
        a = normalize_bar_for_comparison(a)
        b = normalize_bar_for_comparison(b)

        if a == b:
            scores.append(1.0)
        else:
            scores.append(
                SequenceMatcher(None, a, b, autojunk=False).ratio()
            )

    return sum(scores) / len(scores) if scores else 1.0


def find_repeat_candidates(signatures):
    """Sucht ähnliche Taktfolgen an verschiedenen Positionen."""
    count = len(signatures)
    max_length = min(MAX_CANDIDATE_LENGTH, count // 2)
    candidates = []

    for length in range(2, max_length + 1):
        for first_start in range(0, count - 2 * length + 1):
            first = signatures[first_start:first_start + length]

            for second_start in range(
                first_start + length,
                count - length + 1,
            ):
                second = signatures[second_start:second_start + length]
                scores = [
                    bar_similarity(a, b)
                    for a, b in zip(first, second)
                ]

                if not scores:
                    continue

                average = sum(scores) / len(scores)
                if (
                    average >= MIN_CANDIDATE_SIMILARITY
                    and min(scores) >= MIN_SINGLE_BAR_SIMILARITY
                ):
                    candidates.append({
                        "first_start": first_start,
                        "second_start": second_start,
                        "length": length,
                        "similarity": average,
                    })

    unique = []
    seen = set()

    for candidate in candidates:
        key = (
            candidate["first_start"],
            candidate["second_start"],
            candidate["length"],
        )
        if key not in seen:
            seen.add(key)
            unique.append(candidate)

    return unique


def select_repeated_sections(candidates):
    """Wählt direkt aufeinanderfolgende Wiederholungskandidaten aus."""
    adjacent = [
        candidate
        for candidate in candidates
        if candidate["second_start"]
        == candidate["first_start"] + candidate["length"]
    ]

    adjacent.sort(
        key=lambda item: (
            -item["length"],
            -item["similarity"],
            item["first_start"],
        )
    )

    selected = []

    for candidate in adjacent:
        start = candidate["first_start"]
        end = candidate["second_start"] + candidate["length"]

        overlaps = any(
            start < existing["end"] and existing["start"] < end
            for existing in selected
        )

        if not overlaps:
            selected.append({
                **candidate,
                "start": start,
                "end": end,
                "section_length": end - start,
            })

    selected.sort(key=lambda item: item["start"])
    return selected


def find_alternate_ending_candidates(signatures):
    """Sucht zwei direkt aufeinanderfolgende Folgen mit verschiedenen Endtakten."""
    count = len(signatures)
    max_shared = min(MAX_CANDIDATE_LENGTH, count // 2 - 1)
    candidates = []

    for shared_length in range(2, max_shared + 1):
        passage_length = shared_length + 1

        for first_start in range(0, count - 2 * passage_length + 1):
            second_start = first_start + passage_length
            first = signatures[first_start:first_start + passage_length]
            second = signatures[second_start:second_start + passage_length]

            shared_scores = [
                bar_similarity(first[index], second[index])
                for index in range(shared_length)
            ]

            if not shared_scores:
                continue

            shared_average = sum(shared_scores) / len(shared_scores)
            ending_similarity = bar_similarity(first[-1], second[-1])

            if (
                shared_average >= MIN_SHARED_ENDING_SIMILARITY
                and min(shared_scores) >= MIN_SHARED_ENDING_SIMILARITY
                and ending_similarity
                <= shared_average - MIN_ENDING_DIFFERENCE
            ):
                candidates.append({
                    "first_start": first_start,
                    "second_start": second_start,
                    "shared_length": shared_length,
                    "shared_similarity": shared_average,
                    "ending_similarity": ending_similarity,
                    "start": first_start,
                    "end": second_start + passage_length,
                })

    return candidates


def select_alternate_ending_candidates(candidates):
    """Behält die längsten nicht überlappenden Endungs-Kandidaten."""
    candidates = sorted(
        candidates,
        key=lambda item: (
            -item["shared_length"],
            -item["shared_similarity"],
            item["ending_similarity"],
            item["first_start"],
        ),
    )

    selected = []

    for candidate in candidates:
        overlaps = any(
            candidate["start"] < existing["end"]
            and existing["start"] < candidate["end"]
            for existing in selected
        )
        if not overlaps:
            selected.append(candidate)

    return sorted(selected, key=lambda item: item["start"])


def abc_comment_block(raw_output, key, title, category, expected):
    """Schreibt den MIDI2ABC-Rohoutput als ABC-Kommentare."""
    lines = [
        f"% ===== DIAGNOSE: {key} — {title} =====",
        f"% Kategorie: {category}",
        (
            f"% MANUELL ERWARTET: {expected}"
            if expected
            else "% MANUELL ERWARTET: (nicht angegeben)"
        ),
        "% ----- MIDI2ABC-OUTPUT (unverändert, kommentiert) -----",
    ]

    for raw_line in raw_output.splitlines():
        lines.append(f"% RAW | {raw_line}")

    if raw_output.endswith("\n"):
        lines.append("% RAW |")

    lines.append("% ----- ENDE MIDI2ABC-OUTPUT -----")
    return lines


def reference_lines(key):
    """Gibt eine hinterlegte Zusammenfassung der Partiturform aus."""
    summary = REFERENCE_SUMMARIES.get(key)
    if not summary:
        return []

    return [
        "% ----- AUSGEWERTETE PARTITUR-ABC-REFERENZ -----",
        *summary,
        "% ----- ENDE PARTITURREFERENZ -----",
    ]


def diagnostic_lines(voices, initial_meter):
    """Schreibt Taktzählung und Wiederholungs-/Endungskandidaten."""
    lines = []

    for voice_number, voice in enumerate(voices, start=1):
        bars = voice["bars"]
        lines.append(
            f"% MIDI-Analyse Stimme {voice_number}: "
            f"{len(bars)} Takte erkannt"
        )
        for index, bar in enumerate(bars):
            lines.append(f"%   MIDI-Takt {index + 1}: {bar}")

    signatures, error = signatures_for_bars(voices, initial_meter)
    if error:
        lines.append(f"% MIDI-Ähnlichkeitsanalyse nicht möglich: {error}")
        return lines

    active_indices = list(range(len(signatures)))
    skipped = []

    while active_indices:
        index = active_indices[0]
        if not all(
            is_silence_bar(voice["bars"][index])
            for voice in voices
        ):
            break
        skipped.append(index)
        active_indices.pop(0)

    if skipped:
        skipped_numbers = ", ".join(str(index + 1) for index in skipped)
        lines.append(
            f"% Führende Stille bei MIDI-Takt/Takten {skipped_numbers} "
            "bei der Formsuche ignoriert."
        )

    active_signatures = [signatures[index] for index in active_indices]

    repeat_candidates = find_repeat_candidates(active_signatures)
    repeat_sections = select_repeated_sections(repeat_candidates)

    if repeat_sections:
        lines.append(
            "% Wiederholte MIDI-Abschnitte "
            "(heuristische Ähnlichkeitstreffer):"
        )
        for number, section in enumerate(repeat_sections, start=1):
            first_bar = active_indices[section["start"]] + 1
            last_bar = active_indices[section["end"] - 1] + 1
            lines.append(
                f"%   Abschnitt {number}: MIDI-Takte "
                f"{first_bar}–{last_bar}; "
                f"{section['length']}-taktige Folge zweimal; "
                f"Ähnlichkeit {section['similarity']:.2f}"
            )

    # Variantenendungen erst nach dem zuerst erkannten wiederholten Abschnitt
    # untersuchen, damit ähnliche Motive aus einem früheren Teil nicht stören.
    alternate_search_start = 0
    if repeat_sections:
        first_repeat = min(repeat_sections, key=lambda item: item["start"])
        alternate_search_start = first_repeat["end"]

    alternate_signatures = active_signatures[alternate_search_start:]
    alternate_indices = active_indices[alternate_search_start:]

    alternate_candidates = find_alternate_ending_candidates(
        alternate_signatures
    )
    alternate_sections = select_alternate_ending_candidates(
        alternate_candidates
    )

    if alternate_sections:
        lines.append(
            "% Mögliche MIDI-Wiederholungen mit Variantenendungen "
            "(heuristische Kandidaten, bitte musikalisch prüfen):"
        )

        for number, candidate in enumerate(alternate_sections, start=1):
            first_start = candidate["first_start"]
            second_start = candidate["second_start"]
            shared_length = candidate["shared_length"]

            first_shared_start = alternate_indices[first_start] + 1
            first_shared_end = (
                alternate_indices[first_start + shared_length - 1] + 1
            )
            first_ending = alternate_indices[first_start + shared_length] + 1

            second_shared_start = alternate_indices[second_start] + 1
            second_shared_end = (
                alternate_indices[second_start + shared_length - 1] + 1
            )
            second_ending = (
                alternate_indices[second_start + shared_length] + 1
            )

            lines.append(
                f"%   Kandidat {number}: gemeinsame Folge "
                f"{first_shared_start}–{first_shared_end} und "
                f"{second_shared_start}–{second_shared_end}; "
                f"Endtakte {first_ending} und {second_ending}; "
                f"gemeinsamer Teil "
                f"{candidate['shared_similarity']:.2f}, "
                f"Endtakte {candidate['ending_similarity']:.2f}"
            )

    if not repeat_sections and not alternate_sections:
        lines.append(
            "% Keine Wiederholungs- oder Variantenendungs-Kandidaten "
            "oberhalb der Suchschwellen gefunden."
        )

    return lines


def balanced_slices(items, max_size):
    if not items:
        return []

    line_count = math.ceil(len(items) / max_size)
    base, extra = divmod(len(items), line_count)
    result = []
    start = 0

    for line_number in range(line_count):
        size = base + (1 if line_number < extra else 0)
        result.append(items[start:start + size])
        start += size

    return result


def format_voice_bars(bars, key_changes=None):
    """
    Formatiert Takte. Anfangsruhen werden ausgelassen und K:-Felder
    stets als eigene ABC-Zeile ausgegeben.
    """
    key_changes = key_changes or {}
    output = []
    group = []

    def flush_group():
        nonlocal group
        if group:
            output.append(" | ".join(group) + " |")
            group = []

    # Führende reine Ruhetakte aus der Notenausgabe entfernen.
    first_music_bar = 0
    while (
        first_music_bar < len(bars)
        and is_silence_bar(bars[first_music_bar])
    ):
        first_music_bar += 1

    # Schlüsselwechsel vor oder während der ausgelassenen Ruhe bleiben
    # erhalten, werden aber vor dem ersten ausgegebenen Takt gesetzt.
    adjusted_keys = {}
    for index, keys in key_changes.items():
        if index <= first_music_bar:
            new_index = first_music_bar
        else:
            new_index = index
        adjusted_keys.setdefault(new_index, []).extend(keys)

    emitted_keys = set()

    for index in range(first_music_bar, len(bars)):
        if index in adjusted_keys:
            flush_group()
            for key in adjusted_keys[index]:
                output.append(f"K:{key}")
            emitted_keys.add(index)

        text = bars[index].strip()
        if not text:
            continue

        # Sicherheitshalber trenne inline-K-Felder auch dann ab, wenn
        # sie unerwartet noch im Takttext stehen.
        inline_keys = re.findall(
            r"(?<!\S)K\s*:\s*([^\s|]+)",
            text,
        )
        text = re.sub(
            r"(?<!\S)K\s*:\s*[^\s|]+",
            " ",
            text,
        ).strip()

        if inline_keys:
            flush_group()
            for key in inline_keys:
                output.append(f"K:{key}")

        # Leere oder reine Anfangsruhe nicht übernehmen.
        if not text or is_silence_bar(text):
            continue

        group.append(text)

        if len(group) >= MAX_BARS_PER_LINE:
            flush_group()

    flush_group()

    # Schlüsselwechsel am Ende des Musikmaterials nicht verlieren.
    for index in sorted(key_changes):
        if index >= len(bars):
            for key in key_changes[index]:
                output.append(f"K:{key}")

    return output


def build_abc_block(number, title, key, header, voices):
    lines = [f"X:{number}", f"T:{title}", f"I:{key}"]
    lines.extend(header)

    for voice in voices:
        lines.append(voice["label"])
        lines.extend(voice["directives"])
        lines.extend(
            format_voice_bars(
                voice["bars"],
                voice.get("key_changes", {}),
            )
        )

    return "\n".join(lines).strip()


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Konvertiert MIDI-Dateien nach ABC und schreibt Rohoutput, "
            "Partiturreferenz und MIDI-Diagnose in spillefolk.abc."
        )
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Verarbeite höchstens die ersten N Listeneinträge.",
    )
    parser.add_argument(
        "--key",
        type=str,
        default=None,
        help="Verarbeite nur einen Tune mit genau diesem Key.",
    )
    parser.add_argument(
        "--expected",
        type=str,
        default=None,
        help="Fügt eine manuelle Formbeschreibung als Kommentar ein.",
    )
    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit muss eine positive Zahl sein.")

    if args.key is not None and not args.key.strip():
        parser.error("--key darf nicht leer sein.")

    if not which("midi2abc"):
        print("[FEHLER] midi2abc nicht gefunden.", file=sys.stderr)
        return 1

    try:
        html = fetch_list(LIST_URL)
    except Exception as error:
        print(
            f"[FEHLER] Linkliste konnte nicht geladen werden: {error}",
            file=sys.stderr,
        )
        return 1

    html_parser = NodeParser()
    html_parser.feed(html)
    entries = html_parser.entries

    if not entries:
        print("[FEHLER] Keine Keys ab „Engelsk“ gefunden.", file=sys.stderr)
        return 1

    if args.key is not None:
        requested_key = args.key.strip()
        entries = [entry for entry in entries if entry[0] == requested_key]

        if not entries:
            print(
                f"[FEHLER] Key {requested_key!r} wurde in der "
                "eingelesenen Liste nicht gefunden.",
                file=sys.stderr,
            )
            return 1

    if args.limit is not None:
        entries = entries[:args.limit]

    print(f"Verarbeitet werden: {len(entries)} Tune(s)")
    blocks = []
    missing = []
    failed = []

    for number, (key, title, category) in enumerate(entries, start=1):
        midi_path = MIDI_DIR / f"{key}.mid"

        if not midi_path.is_file():
            print(f"[{number}/{len(entries)}] Fehlt: {midi_path}")
            missing.append(key)
            continue

        meter = get_target_meter(category, title)
        is_two_four = meter == "2/4"
        midi_meter = "1/2" if is_two_four else meter

        print(f"[{number}/{len(entries)}] {category} — {title}")

        command = ["midi2abc"]
        if midi_meter and midi_meter != "UNREGELMÆSSIG":
            command.extend(["-m", midi_meter])
        command.extend(["-f", str(midi_path)])

        try:
            result = subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True,
                errors="replace",
            )
        except (subprocess.CalledProcessError, OSError) as error:
            detail = getattr(error, "stderr", None)
            if detail:
                detail = detail.strip()
            print(f"  [FEHLER] {detail or error}", file=sys.stderr)
            failed.append(key)
            continue

        header, voices = split_header_and_voices(result.stdout)
        detected_meter = get_initial_meter(header)

        if is_two_four:
            output_meter = "2/4"
            initial_meter = "2/4"
        else:
            output_meter = meter
            initial_meter = detected_meter

        if output_meter and output_meter != "UNREGELMÆSSIG":
            header = [
                line for line in header
                if not re.match(r"^\s*M\s*:", line)
            ]
            header.insert(0, f"M:{output_meter}")

        header = preserve_output_length(header)

        for voice in voices:
            (
                voice["bars"],
                voice["meter_changes"],
                voice["key_changes"],
            ) = parse_midi_music(voice["music_lines"])

        expected = args.expected
        if not expected and key == "en-bjzzrke":
            expected = (
                "Teil 1: 8 Takte, wiederholt. Teil 2: 7 gemeinsame Takte "
                "+ 1. Endung; danach dieselben 7 gemeinsamen Takte "
                "+ 2. Endung."
            )
        elif not expected and key == "tr-gamlem":
            expected = (
                "MIDI-Takte 2–17: 8 Takte zweimal. Danach 7 gemeinsame "
                "Takte mit Endungen in MIDI-Takt 25 und 33."
            )

        comments = abc_comment_block(
            result.stdout,
            key,
            title,
            category,
            expected,
        )
        comments.extend(reference_lines(key))
        comments.extend(diagnostic_lines(voices, initial_meter))
        comments.append(
            "% ===== ABC-AUSGABE OHNE AUTOMATISCHE WIEDERHOLUNGEN ====="
        )

        abc_block = build_abc_block(
            number,
            title,
            key,
            header,
            voices,
        )
        blocks.append("\n".join(comments) + "\n" + abc_block)

        voice_counts = ", ".join(
            str(len(voice["bars"])) for voice in voices
        )
        print(
            f"  Diagnose geschrieben: {len(voices)} Stimme(n), "
            f"MIDI-Taktzahlen: {voice_counts or 'keine'}"
        )

    if not blocks:
        print("[FEHLER] Es wurden keine ABC-Blöcke erzeugt.", file=sys.stderr)
        return 1

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        "\n\n".join(blocks) + "\n\n",
        encoding="utf-8",
    )

    print(f"Fertig: Diagnose und ABC stehen in {OUTPUT_FILE}")
    print(f"Fehlende MIDI-Dateien: {len(missing)}")
    print(f"Fehler: {len(failed)}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
