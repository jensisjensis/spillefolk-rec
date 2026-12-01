#!/usr/bin/env python3
"""Lädt Spillefolk-PDFs, erstellt MusicXML/ABC und vergleicht MIDI-ABC."""

import argparse
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


LIST_URL = "https://www.spillefolk.dk/nodesamling/listnode.php"
PDF_URL = "https://www.spillefolk.dk/nodesamling/pdf/{key}.pdf"

DEFAULT_AUDIVERIS = Path("/opt/audiveris/bin/Audiveris")
DEFAULT_XML2ABC = Path("/home/jens/skripte/xml2abc.py")

# ABC-Taktstriche; die längeren Formen stehen zuerst.
ABC_BAR_RE = re.compile(
    r"::|:\|\s*\d*|\|:\s*\d*|\|\||\|]|\[\||\|\s*\d*"
)
PITCH_RE = re.compile(r"([_^=]{0,2})([A-Ga-g])([',]*)")


class NodeParser(HTMLParser):
    """Liest Tune-Key, Titel und Kategorie aus der Spillefolk-Liste."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.category = ""
        self.in_heading = False
        self.heading = []
        self.in_anchor = False
        self.href = ""
        self.anchor = []
        self.after_engelsk = False
        self.entries = []
        self.seen = set()

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in ("h2", "h3", "h4"):
            self.in_heading = True
            self.heading = []
        elif tag == "a":
            self.in_anchor = True
            self.href = dict(attrs).get("href", "")
            self.anchor = []

    def handle_data(self, data):
        text = " ".join(data.split())
        if not text:
            return
        if self.in_heading:
            self.heading.append(text)
        if self.in_anchor:
            self.anchor.append(text)

    def handle_endtag(self, tag):
        tag = tag.lower()

        if tag in ("h2", "h3", "h4") and self.in_heading:
            self.category = " ".join(self.heading).strip()
            if self.category.casefold() == "engelsk":
                self.after_engelsk = True
            self.in_heading = False
            self.heading = []
            return

        if tag == "a" and self.in_anchor:
            title = " ".join(self.anchor).strip()
            match = re.search(r"[?&]key=([A-Za-z0-9_-]+)", self.href)

            if self.after_engelsk and match:
                key = match.group(1)
                if key not in self.seen and self.category:
                    self.entries.append((key, title, self.category))
                    self.seen.add(key)

            self.in_anchor = False
            self.href = ""
            self.anchor = []


def fetch_bytes(url):
    request = Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; TuneAnalysis/1.0)"},
    )
    with urlopen(request, timeout=90) as response:
        return response.read()


def fetch_tune_list():
    html = fetch_bytes(LIST_URL).decode("utf-8", errors="replace")
    parser = NodeParser()
    parser.feed(html)
    return parser.entries


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def download_pdf(key, pdf_dir):
    pdf_dir.mkdir(parents=True, exist_ok=True)
    path = pdf_dir / f"{key}.pdf"

    if path.is_file() and path.stat().st_size > 0:
        return path, "bereits vorhanden"

    data = fetch_bytes(PDF_URL.format(key=key))
    if not data.startswith(b"%PDF"):
        raise RuntimeError("Der heruntergeladene Inhalt ist keine PDF-Datei.")

    path.write_bytes(data)
    return path, "heruntergeladen"


def run_midi_pipeline(key, midi_dir, midi_script, work_dir, script_dir):
    """Startet das vorhandene MIDI-zu-ABC-Skript isoliert für einen Key."""
    midi_path = midi_dir / f"{key}.mid"
    if not midi_path.is_file():
        return None, f"MIDI-Datei fehlt: {midi_path}"

    run_dir = work_dir / "midi"
    run_dir.mkdir(parents=True, exist_ok=True)

    linked_midis = run_dir / "midis"
    if not linked_midis.exists():
        linked_midis.symlink_to(midi_dir.resolve(), target_is_directory=True)

    output_path = run_dir / "spillefolk.abc"
    if output_path.exists():
        output_path.unlink()

    env = os.environ.copy()
    pythonpath = [str(script_dir)]
    if env.get("PYTHONPATH"):
        pythonpath.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(pythonpath)

    command = [
        sys.executable,
        str(midi_script.resolve()),
        "--key",
        key,
    ]

    try:
        result = subprocess.run(
            command,
            cwd=run_dir,
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=300,
        )
    except Exception as error:
        return None, f"MIDI-Skript konnte nicht gestartet werden: {error}"

    if result.returncode != 0 or not output_path.is_file():
        detail = (result.stderr or result.stdout).strip()
        return None, (
            f"MIDI-ABC-Lauf fehlgeschlagen (Exit {result.returncode}). "
            f"{detail[-2000:]}"
        )

    return output_path.read_text(encoding="utf-8", errors="replace"), None


def run_audiveris(pdf_path, work_dir, executable):
    """Exportiert MusicXML mit Audiveris und protokolliert den Aufruf."""
    output_dir = work_dir / "audiveris"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Veraltete Exporte löschen, damit sie nicht als neuer Lauf gelten.
    for pattern in ("*.mxl", "*.xml"):
        for old_file in output_dir.rglob(pattern):
            try:
                old_file.unlink()
            except OSError:
                pass

    command = [
        str(executable),
        "-batch",
        "-export",
        "-output",
        str(output_dir.resolve()),
        "-option",
        "org.audiveris.omr.text.Language.defaultSpecification=",
        str(pdf_path.resolve()),
    ]

    result = subprocess.run(
        command,
        cwd=work_dir,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=900,
    )

    log_path = work_dir / "audiveris.log"
    write_text(
        log_path,
        "COMMAND:\n"
        + " ".join(command)
        + "\n\nSTDOUT:\n"
        + result.stdout
        + "\n\nSTDERR:\n"
        + result.stderr,
    )

    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(
            f"Audiveris fehlgeschlagen (Exit {result.returncode}); "
            f"Log: {log_path}\n{detail[-2000:]}"
        )

    exports = [
        path for path in output_dir.rglob("*")
        if path.is_file()
        and path.suffix.lower() in {".mxl", ".xml"}
        and path.name.lower() != "container.xml"
    ]
    if not exports:
        raise RuntimeError(
            f"Audiveris hat keine .mxl/.xml-Datei in {output_dir} erzeugt. "
            f"Details: {log_path}"
        )

    return output_dir, log_path


def extract_musicxml(audiveris_dir, work_dir):
    """Liest XML direkt ein oder extrahiert sie aus einer MXL-Datei."""
    mxl_files = sorted(audiveris_dir.rglob("*.mxl"))
    if mxl_files:
        mxl_path = mxl_files[0]
        with zipfile.ZipFile(mxl_path) as archive:
            candidates = [
                name for name in archive.namelist()
                if name.lower().endswith(".xml")
                and "meta-inf/" not in name.lower()
                and not name.lower().endswith("container.xml")
            ]
            if not candidates:
                raise RuntimeError(f"Kein MusicXML-Inhalt in {mxl_path}")

            member = max(
                candidates,
                key=lambda name: archive.getinfo(name).file_size,
            )
            xml_path = work_dir / "score.musicxml"
            xml_path.write_bytes(archive.read(member))
            return xml_path, f"{mxl_path.name} → {member}"

    xml_files = [
        path for path in audiveris_dir.rglob("*.xml")
        if path.name.lower() != "container.xml"
        and "meta-inf" not in str(path).lower()
    ]
    if xml_files:
        xml_path = max(xml_files, key=lambda path: path.stat().st_size)
        return xml_path, xml_path.name

    raise RuntimeError(f"Kein MusicXML-Export in {audiveris_dir} gefunden.")


def xml_repeat_markers(xml_path):
    """Liest Wiederholungen und Endungen direkt aus MusicXML aus."""
    try:
        root = ET.parse(xml_path).getroot()
    except (ET.ParseError, OSError) as error:
        return [f"MusicXML konnte nicht für Marker gelesen werden: {error}"]

    results = []

    for measure_index, measure in enumerate(
        (element for element in root.iter() if element.tag.split("}")[-1] == "measure"),
        start=1,
    ):
        measure_number = measure.attrib.get("number", str(measure_index))

        for element in measure.iter():
            tag = element.tag.split("}")[-1]

            if tag == "repeat":
                direction = element.attrib.get("direction", "unbekannt")
                times = element.attrib.get("times")
                suffix = f", Anzahl {times}" if times else ""
                results.append(
                    f"Takt {measure_number}: Wiederholung {direction}{suffix}"
                )

            elif tag == "ending":
                number = element.attrib.get("number", "?")
                ending_type = element.attrib.get("type", "unbekannt")
                results.append(
                    f"Takt {measure_number}: Endung {number}, {ending_type}"
                )

    return results or ["Keine Wiederholungs-/Endungsmarker im MusicXML gefunden."]


def run_xml2abc(xml_path, work_dir, script):
    """Führt xml2abc aus und liest ABC von stdout oder aus einer Datei."""
    # Alte ABC-Dateien im Tune-Ordner entfernen, um veraltete Ausgaben
    # nicht als Ergebnis dieses Laufs zu verwenden.
    for old_file in work_dir.glob("*.abc"):
        try:
            old_file.unlink()
        except OSError:
            pass

    command = [
        sys.executable,
        str(script.resolve()),
        str(xml_path.resolve()),
    ]
    result = subprocess.run(
        command,
        cwd=work_dir,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=300,
    )

    log_path = work_dir / "xml2abc.log"
    write_text(
        log_path,
        "COMMAND:\n"
        + " ".join(command)
        + "\n\nSTDOUT:\n"
        + result.stdout
        + "\n\nSTDERR:\n"
        + result.stderr,
    )

    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(
            f"xml2abc fehlgeschlagen (Exit {result.returncode}); "
            f"Log: {log_path}\n{detail[-2000:]}"
        )

    stdout = result.stdout.strip()
    if stdout:
        start = re.search(r"(?m)^\s*X\s*:", stdout)
        if start:
            return stdout[start.start():].strip(), log_path
        if re.search(r"(?m)^\s*K\s*:", stdout):
            return stdout, log_path

    abc_files = sorted(work_dir.glob("*.abc"))
    if abc_files:
        return (
            abc_files[-1].read_text(encoding="utf-8", errors="replace"),
            log_path,
        )

    raise RuntimeError(
        "xml2abc lieferte kein ABC auf stdout und erzeugte keine .abc-Datei. "
        f"Log: {log_path}"
    )


def extract_music_text(abc_text):
    """Entfernt ABC-Kopffelder und Kommentare, behält Notenzeilen."""
    music_lines = []

    for raw_line in abc_text.splitlines():
        line = raw_line.split("%", 1)[0].replace("\\", " ").strip()
        if not line:
            continue

        # ABC-Kopffelder wie X:, T:, M:, L:, K: oder V: überspringen.
        if re.match(r"^[A-Za-z+]\s*:", line):
            continue

        music_lines.append(line)

    text = " ".join(music_lines)
    text = re.sub(r"\[(?:K|M|L|Q|V|P|I|R):[^\]]*\]", " ", text)
    return " ".join(text.split())


def parse_abc_structure(abc_text):
    """Zählt Takte und erhält Taktstrich-, Wiederholungs- und Endungsmarker."""
    text = extract_music_text(abc_text)
    bars = []
    markers = []
    current = []
    position = 0

    def flush_bar():
        nonlocal current
        content = " ".join(" ".join(current).split()).strip()
        if content:
            bars.append(content)
        current = []

    for match in ABC_BAR_RE.finditer(text):
        before = text[position:match.start()].strip()
        if before:
            current.append(before)

        flush_bar()
        marker = match.group(0).strip()

        # Ein einfacher Taktstrich trennt Takte, ist aber kein
        # Wiederholungs- oder Endungsmarker.
        if marker != "|":
            markers.append((len(bars), marker))

        position = match.end()

    tail = text[position:].strip()
    if tail:
        current.append(tail)
    flush_bar()

    return bars, markers


def extract_pitch_events(abc_text):
    """Extrahiert grobe Tonklassen; Akkorde gelten als simultane Ereignisse."""
    text = extract_music_text(abc_text)
    token_re = re.compile(r"\[([^\]]+)\]|([_^=]{0,2}[A-Ga-g][',]*)")
    natural_pitch = {
        "C": 0, "D": 2, "E": 4, "F": 5,
        "G": 7, "A": 9, "B": 11,
    }
    events = []

    for match in token_re.finditer(text):
        source = match.group(1) if match.group(1) is not None else match.group(2)
        pitches = []

        for accidental, letter, _octave in PITCH_RE.findall(source):
            pitch = natural_pitch[letter.upper()]
            if accidental.startswith("^"):
                pitch += len(accidental)
            elif accidental.startswith("_"):
                pitch -= len(accidental)
            pitches.append(pitch % 12)

        if pitches:
            events.append(tuple(sorted(pitches)))

    return events


def extract_midi_abc(report):
    marker = "% ===== ABC-AUSGABE"
    index = report.find(marker)
    return report[index:] if index >= 0 else report


def midi_diagnostics(report):
    lines = []
    for line in report.splitlines():
        text = line.strip().lstrip("%").strip()
        if (
            text.startswith("MIDI-Abschnitt ")
            or text.startswith("MIDI-Takte ")
            or text.startswith("Führende Stille")
            or text.startswith("Keine ")
        ):
            lines.append(text)
    return lines


def compare_abc(midi_abc, score_abc):
    midi_bars, midi_markers = parse_abc_structure(midi_abc)
    score_bars, score_markers = parse_abc_structure(score_abc)
    midi_events = extract_pitch_events(midi_abc)
    score_events = extract_pitch_events(score_abc)

    similarity = None
    if midi_events and score_events:
        similarity = SequenceMatcher(
            None, midi_events, score_events, autojunk=False
        ).ratio()

    return {
        "midi_bars": len(midi_bars),
        "score_bars": len(score_bars),
        "midi_markers": midi_markers,
        "score_markers": score_markers,
        "midi_events": len(midi_events),
        "score_events": len(score_events),
        "similarity": similarity,
    }


def format_markers(markers):
    if not markers:
        return "keine Wiederholungs-/Endungsmarker in ABC erkannt"

    result = []
    for bars_before, marker in markers:
        position = "vor Takt 1" if bars_before == 0 else f"nach Takt {bars_before}"
        result.append(f"{position}: {marker}")
    return "; ".join(result)


def cleanup_success(pdf_path, work_dir):
    """Löscht große Zwischenstände, behält beide ABC-Dateien."""
    removed = []

    if pdf_path and pdf_path.exists():
        pdf_path.unlink()
        removed.append(str(pdf_path))

    for name in ("audiveris",):
        path = work_dir / name
        if path.exists():
            shutil.rmtree(path)
            removed.append(str(path))

    for name in ("score.musicxml", "audiveris.log", "xml2abc.log"):
        path = work_dir / name
        if path.is_file():
            path.unlink()
            removed.append(str(path))

    # Bereinigt zusätzlich verbliebene Audiveris-Temporärdateien im
    # Tune-Verzeichnis; ABC-Dateien bleiben unangetastet.
    for suffix in (".omr", ".mxl", ".xml"):
        for path in work_dir.rglob(f"*{suffix}"):
            if path.is_file():
                path.unlink()
                removed.append(str(path))

    return removed


def analyze_one(entry, args, script_dir):
    key, title, category = entry
    work_dir = args.work_dir / key
    work_dir.mkdir(parents=True, exist_ok=True)

    lines = [
        f"KEY: {key}",
        f"Titel: {title}",
        f"Kategorie: {category}",
        f"Arbeitsverzeichnis: {work_dir.resolve()}",
    ]

    midi_abc = None
    score_abc = None
    pdf_path = None
    xml_path = None

    try:
        pdf_path, status = download_pdf(key, args.work_dir / "pdf")
        lines.append(f"PDF: {status} — {pdf_path.resolve()}")
    except Exception as error:
        lines.append(f"PDF-FEHLER: {error}")

    try:
        midi_report, error = run_midi_pipeline(
            key=key,
            midi_dir=args.midi_dir,
            midi_script=args.midi_script,
            work_dir=work_dir,
            script_dir=script_dir,
        )
        if error:
            lines.append(f"MIDI-FEHLER: {error}")
        else:
            midi_abc = extract_midi_abc(midi_report)
            lines.append("MIDI-ABC: erzeugt")
            diagnostics = midi_diagnostics(midi_report)
            if diagnostics:
                lines.append("MIDI-Diagnose:")
                lines.extend(f"  - {item}" for item in diagnostics)
            else:
                lines.append("MIDI-Diagnose: keine Formtreffer gefunden.")
    except Exception as error:
        lines.append(f"MIDI-FEHLER: {error}")

    if pdf_path is not None:
        try:
            audiveris_dir, audiveris_log = run_audiveris(
                pdf_path, work_dir, args.audiveris
            )
            lines.append(f"Audiveris: Export erfolgreich; Log: {audiveris_log}")

            xml_path, xml_source = extract_musicxml(audiveris_dir, work_dir)
            lines.append(f"MusicXML: {xml_source} — {xml_path}")

            lines.append("Wiederholungs-/Endungszeichen aus MusicXML:")
            lines.extend(
                f"  - {item}" for item in xml_repeat_markers(xml_path)
            )

            score_abc, xml_log = run_xml2abc(
                xml_path, work_dir, args.xml2abc
            )
            score_path = work_dir / "score.abc"
            write_text(score_path, score_abc.rstrip() + "\n")
            lines.append(f"Partitur-ABC: erzeugt — {score_path}; Log: {xml_log}")
        except Exception as error:
            lines.append(f"PDF/OMR-FEHLER: {error}")

    successful = midi_abc is not None and score_abc is not None

    if successful:
        result = compare_abc(midi_abc, score_abc)
        lines.extend([
            "Vergleich:",
            f"  MIDI-ABC-Takte: {result['midi_bars']}",
            f"  Partitur-ABC-Takte: {result['score_bars']}",
            "  MIDI-ABC-Marker: " + format_markers(result["midi_markers"]),
            "  Partitur-ABC-Marker: " + format_markers(result["score_markers"]),
            f"  MIDI-Notenereignisse: {result['midi_events']}",
            f"  Partitur-Notenereignisse: {result['score_events']}",
        ])

        if result["similarity"] is None:
            lines.append("  Notenfolgenähnlichkeit: nicht berechenbar.")
        else:
            lines.append(
                "  Notenfolgenähnlichkeit (grober Tonklassenvergleich): "
                f"{result['similarity']:.1%}"
            )

        lines.append(
            "  Hinweis: Der Tonklassenvergleich berücksichtigt keine "
            "Notenlängen und keine impliziten Vorzeichen. Er ist ein "
            "Orientierungswert."
        )

        if args.cleanup:
            removed = cleanup_success(pdf_path, work_dir)
            lines.append("Bereinigung: erfolgreich; Zwischenstände gelöscht.")
            lines.extend(f"  - gelöscht: {path}" for path in removed)
            lines.append(
                f"  - behalten: {work_dir / 'score.abc'} und "
                f"{work_dir / 'midi' / 'spillefolk.abc'}"
            )
        else:
            lines.append(
                "Bereinigung: deaktiviert; Zwischenstände wurden behalten."
            )
    else:
        lines.append(
            "Vergleich/Bereinigung: nicht vollständig erfolgreich; "
            "Zwischenstände bleiben zur Fehlersuche erhalten."
        )

    return "\n".join(lines)


def main():
    script_dir = Path(__file__).resolve().parent

    parser = argparse.ArgumentParser(
        description=(
            "Lädt Spillefolk-PDFs, konvertiert sie mit Audiveris/xml2abc "
            "und vergleicht Partitur-ABC mit MIDI-ABC."
        )
    )
    parser.add_argument("--limit", type=int, default=1,
                        help="Anzahl der Keys ab Kategorie Engelsk.")
    parser.add_argument("--offset", type=int, default=0,
                        help="Einträge ab Engelsk überspringen.")
    parser.add_argument("--keys",
                        help="Kommagetrennte Keys, z. B. en-bjzzrke,tr-gamlem.")
    parser.add_argument("--audiveris", type=Path, default=DEFAULT_AUDIVERIS)
    parser.add_argument("--xml2abc", type=Path, default=DEFAULT_XML2ABC)
    parser.add_argument("--midi-script", type=Path,
                        default=script_dir / "midis_zu_abc.sh")
    parser.add_argument("--midi-dir", type=Path,
                        default=script_dir / "midis")
    parser.add_argument("--work-dir", type=Path,
                        default=script_dir / "auswertung_arbeitsdateien")
    parser.add_argument("--output", type=Path,
                        default=script_dir / "auswertung.txt")
    parser.add_argument(
        "--keep-intermediates",
        action="store_true",
        help="PDF, MusicXML und Logs auch nach erfolgreichem Lauf behalten.",
    )
    args = parser.parse_args()

    if args.limit < 1:
        parser.error("--limit muss mindestens 1 sein.")
    if args.offset < 0:
        parser.error("--offset darf nicht negativ sein.")

    args.audiveris = args.audiveris.expanduser().resolve()
    args.xml2abc = args.xml2abc.expanduser().resolve()
    args.midi_script = args.midi_script.expanduser().resolve()
    args.midi_dir = args.midi_dir.expanduser().resolve()
    args.work_dir = args.work_dir.expanduser().resolve()
    args.output = args.output.expanduser().resolve()
    args.cleanup = not args.keep_intermediates

    if not args.audiveris.is_file():
        parser.error(f"Audiveris nicht gefunden: {args.audiveris}")
    if not args.xml2abc.is_file():
        parser.error(f"xml2abc.py nicht gefunden: {args.xml2abc}")
    if not args.midi_script.is_file():
        parser.error(f"MIDI-Skript nicht gefunden: {args.midi_script}")
    if not args.midi_dir.is_dir():
        parser.error(f"MIDI-Verzeichnis nicht gefunden: {args.midi_dir}")

    try:
        entries = fetch_tune_list()
    except Exception as error:
        print(f"[FEHLER] Spillefolk-Liste nicht erreichbar: {error}")
        return 1

    if args.keys:
        by_key = {entry[0]: entry for entry in entries}
        requested = [key.strip() for key in args.keys.split(",") if key.strip()]
        missing = [key for key in requested if key not in by_key]
        if missing:
            parser.error("Keys nicht gefunden: " + ", ".join(missing))
        selected = [by_key[key] for key in requested]
    else:
        selected = entries[args.offset:args.offset + args.limit]

    if not selected:
        print("[FEHLER] Keine passenden Keys gefunden.")
        return 1

    report = [
        "Spillefolk: PDF/MusicXML- und MIDI-ABC-Auswertung",
        f"Verarbeitete Keys: {len(selected)}",
        "============================================================",
        "",
    ]

    for index, entry in enumerate(selected, start=1):
        print(f"[{index}/{len(selected)}] {entry[0]} — {entry[1]}")
        try:
            report.append(analyze_one(entry, args, script_dir))
        except Exception as error:
            report.append(
                f"KEY: {entry[0]}\n"
                f"UNERWARTETER FEHLER: {error}\n"
                "Zwischenstände wurden, soweit vorhanden, nicht bereinigt."
            )
        report.append("")

    write_text(args.output, "\n".join(report))
    print(f"Fertig. Bericht: {args.output}")
    print(f"ABC-Dateien und Arbeitsordner: {args.work_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
