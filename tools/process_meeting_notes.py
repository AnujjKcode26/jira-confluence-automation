#!/usr/bin/env python3
"""Extract review-gated action and risk candidates from a Teams transcript JSON file."""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


REQUIRED_FIELDS = (
    "sourceId",
    "sourceVersion",
    "sourceReference",
    "meetingDateTime",
    "language",
    "timezone",
    "transcriptText",
)

TURN_START_RE = re.compile(
    r"(?<!\d)(?P<timestamp>\d{2}:\d{2}:\d{2})\s+"
    r"(?P<speaker>[^:\n]+):\s*"
)
EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)

MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
)
DATE_TEXT = (
    rf"(?:\d{{1,2}}\s+{MONTH}(?:\s+\d{{4}})?|"
    rf"{MONTH}\s+\d{{1,2}}(?:,\s*\d{{4}})?|"
    r"today|tomorrow|next week|next month|end of (?:the )?(?:week|month))"
)
ETA_RE = re.compile(rf"\bby\s+(?P<eta>{DATE_TEXT})\b", re.IGNORECASE)
VAGUE_ETA_RE = re.compile(r"\b(?:soon|shortly|asap)\b", re.IGNORECASE)
ISSUE_DATE_RE = re.compile(
    rf"\b(?:may|might|could|expected to)\s+(?:occur|happen|arise)\s+"
    rf"(?:on|by|around)\s+(?P<date>{DATE_TEXT})\b|"
    rf"\bpotential issue date\s*(?:is|:)\s*(?P<explicit>{DATE_TEXT})\b",
    re.IGNORECASE,
)

ACTION_PATTERNS = (
    re.compile(
        r"\b(?P<subject>I|we)\s+(?:will|shall|need to|have to|must|should)\s+"
        r"(?P<task>.+)",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:must|need to|needs to|should|please)\s+(?P<task>.+)", re.IGNORECASE),
)
OWNERSHIP_ONLY_RE = re.compile(
    r"^(?:take|assume|accept)\s+(?:full\s+)?ownership\b|"
    r"^(?:be|take)\s+responsible\b",
    re.IGNORECASE,
)
SELF_ASSIGNMENT_RE = re.compile(
    r"\bI\s+(?:will\s+)?(?:take|assume|accept)\s+ownership\s+"
    r"(?:of|for)\s+(?:this|the)\s+(?:activity|task|item)\b",
    re.IGNORECASE,
)
EXPLICIT_OWNER_RE = re.compile(
    r"\b(?:assigned to|owned by|owner is|owner:|responsible person is)\s+"
    r"(?P<owner>[A-Z][A-Za-z'-]+(?:\s+[A-Z][A-Za-z'-]+)+)",
    re.IGNORECASE,
)
AMBIGUOUS_OWNER_RE = re.compile(
    r"\b(?:either|one of)\s+[A-Z][A-Za-z'-]+(?:\s+[A-Z][A-Za-z'-]+)+\s+"
    r"(?:or|and)\s+[A-Z][A-Za-z'-]+",
    re.IGNORECASE,
)
RISK_START_RE = re.compile(r"\b(?:risk|blocked|blocker|at risk|failure)\b", re.IGNORECASE)
RISK_CONTINUATION_RE = re.compile(
    r"\b(?:delay(?:ed)?|dependency|not ready|unresolved|not identified|"
    r"responsible for resolving|impact)\b",
    re.IGNORECASE,
)
RISK_REFERENCE_RE = re.compile(r"\b(?:this|that)\s+risk\b", re.IGNORECASE)
PROJECT_RE = re.compile(
    r"\bproject(?:\s+key)?\s*(?:is|:|=)\s*(?P<project>[A-Za-z0-9_-]+)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SpeakerTurn:
    timestamp: str
    speaker: str
    text: str
    turn_time: datetime | None

    @property
    def speaker_name(self) -> str:
        return EMAIL_RE.sub("", self.speaker).strip()

    @property
    def speaker_email(self) -> str | None:
        match = EMAIL_RE.search(self.speaker)
        return match.group(0) if match else None


def add_error(errors: list[dict[str, str]], code: str, message: str) -> None:
    errors.append({"code": code, "message": message})


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def parse_turns(
    transcript: str,
    timezone: ZoneInfo | None,
    meeting_date: datetime | None,
    errors: list[dict[str, str]],
) -> list[SpeakerTurn]:
    markers = list(TURN_START_RE.finditer(transcript))
    if not markers:
        add_error(errors, "no_timestamped_turns", "No timestamped speaker turns were found.")
        return []

    if transcript[: markers[0].start()].strip():
        add_error(errors, "unparsed_transcript_content", "Content before the first timestamped turn was skipped.")

    turns: list[SpeakerTurn] = []
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(transcript)
        text = transcript[marker.end() : end].strip()
        speaker = marker.group("speaker").strip()
        timestamp = marker.group("timestamp")

        try:
            turn_time = datetime.strptime(timestamp, "%H:%M:%S").time()
        except ValueError:
            add_error(errors, "invalid_turn_timestamp", "A speaker turn has an invalid timestamp.")
            continue

        recorded_at = None
        if timezone is not None and meeting_date is not None:
            recorded_at = datetime.combine(meeting_date.date(), turn_time, tzinfo=timezone)

        if not speaker or not text:
            add_error(errors, "incomplete_speaker_turn", "A timestamped speaker turn is missing its speaker or text.")
            continue

        turns.append(
            SpeakerTurn(
                timestamp=timestamp,
                speaker=speaker,
                text=text,
                turn_time=recorded_at,
            )
        )

    return turns


def find_eta(text: str) -> tuple[str | None, bool]:
    match = ETA_RE.search(text)
    if match:
        value = match.group("eta").strip()
        return value, bool(re.match(r"^(?:next week|next month|end of)", value, re.IGNORECASE))

    vague_match = VAGUE_ETA_RE.search(text)
    if vague_match:
        return vague_match.group(0), True
    return None, False


def find_project(text: str) -> str | None:
    match = PROJECT_RE.search(text)
    return match.group("project") if match else None


def base_uncertainty_flags(
    text: str,
    owner_name: str | None,
    owner_email: str | None,
    eta: str | None,
    project: str | None,
    source: dict[str, Any],
) -> list[str]:
    flags: list[str] = []
    if not owner_name:
        flags.append("missing_owner")
    if AMBIGUOUS_OWNER_RE.search(text):
        flags.append("ambiguous_owner")
    if not owner_email:
        flags.append("missing_owner_email")
    if not eta:
        flags.append("missing_eta")
    if project is None:
        flags.append("missing_project")
    if not source.get("sourceId") or not source.get("sourceVersion") or not source.get("sourceReference"):
        flags.append("conflicting_source")
    return flags


def action_matches(sentences: list[str]) -> list[tuple[str, str | None, str]]:
    results: list[tuple[str, str | None, str]] = []
    for sentence in sentences:
        for pattern in ACTION_PATTERNS:
            match = pattern.search(sentence)
            if not match:
                continue
            task = match.groupdict().get("task", "").strip()
            if not task or OWNERSHIP_ONLY_RE.search(task):
                break
            subject = match.groupdict().get("subject")
            subject_name = subject.lower() if subject else None
            results.append((sentence, subject_name, task.rstrip(" .")))
            break
    return results


def explicit_owner(text: str) -> str | None:
    match = EXPLICIT_OWNER_RE.search(text)
    return match.group("owner").strip() if match else None


def make_source_excerpt(turn: SpeakerTurn, sentences: list[str]) -> str:
    return f"{turn.timestamp} {turn.speaker}: {' '.join(sentences)}"


def group_risks(sentences: list[str]) -> list[list[str]]:
    groups: list[list[str]] = []
    current: list[str] = []

    for sentence in sentences:
        if (
            current
            and RISK_REFERENCE_RE.search(sentence)
            and RISK_CONTINUATION_RE.search(sentence)
        ):
            current.append(sentence)
        elif RISK_START_RE.search(sentence):
            if current:
                groups.append(current)
            current = [sentence]
        elif current and RISK_CONTINUATION_RE.search(sentence):
            current.append(sentence)
        elif current:
            groups.append(current)
            current = []

    if current:
        groups.append(current)
    return groups


def action_owner(
    turn: SpeakerTurn,
    sentences: list[str],
    action_sentence: str,
    subject: str | None,
    action_count: int,
) -> tuple[str | None, str | None]:
    owner = explicit_owner(action_sentence)
    if owner:
        email = turn.speaker_email if owner == turn.speaker_name else None
        return owner, email

    if subject == "i":
        return turn.speaker_name, turn.speaker_email

    if action_count == 1 and SELF_ASSIGNMENT_RE.search(" ".join(sentences)):
        return turn.speaker_name, turn.speaker_email

    return None, None


def extract_candidates(
    turns: list[SpeakerTurn],
    source: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    actions: list[dict[str, Any]] = []
    risks: list[dict[str, Any]] = []

    for turn in turns:
        sentences = split_sentences(turn.text)
        matched_actions = action_matches(sentences)

        for sentence, subject, task in matched_actions:
            related_excerpts = [sentence]
            if SELF_ASSIGNMENT_RE.search(" ".join(sentences)):
                ownership_sentence = next(
                    (part for part in sentences if SELF_ASSIGNMENT_RE.search(part)),
                    None,
                )
                if ownership_sentence and ownership_sentence not in related_excerpts:
                    related_excerpts.append(ownership_sentence)

            excerpt = make_source_excerpt(turn, related_excerpts)
            owner_name, owner_email = action_owner(
                turn,
                sentences,
                sentence,
                subject,
                len(matched_actions),
            )
            eta, ambiguous_eta = find_eta(sentence)
            project = find_project(sentence)
            flags = base_uncertainty_flags(
                sentence,
                owner_name,
                owner_email,
                eta,
                project,
                source,
            )
            if ambiguous_eta:
                flags.append("ambiguous_eta")

            actions.append(
                {
                    "description": task,
                    "ownerName": owner_name,
                    "ownerEmail": owner_email,
                    "eta": eta,
                    "proposedProject": project,
                    "sourceExcerpt": excerpt,
                    "uncertaintyFlags": flags,
                    "reviewStatus": "needs_review",
                }
            )

        for group in group_risks(sentences):
            risk_text = " ".join(group)
            excerpt = make_source_excerpt(turn, group)
            owner_name = explicit_owner(risk_text)
            owner_email = turn.speaker_email if owner_name == turn.speaker_name else None
            resolve_eta, ambiguous_eta = find_eta(risk_text)
            issue_date_match = ISSUE_DATE_RE.search(risk_text)
            potential_issue_date = None
            if issue_date_match:
                potential_issue_date = (
                    issue_date_match.group("date") or issue_date_match.group("explicit")
                )
            project = find_project(risk_text)

            flags = base_uncertainty_flags(
                risk_text,
                owner_name,
                owner_email,
                resolve_eta,
                project,
                source,
            )
            if ambiguous_eta:
                flags.append("ambiguous_eta")
            if not potential_issue_date:
                flags.append("missing_issue_date")
            if turn.turn_time is None:
                flags.append("missing_recorded_timestamp")

            risks.append(
                {
                    "description": risk_text,
                    "ownerName": owner_name,
                    "ownerEmail": owner_email,
                    "resolveEta": resolve_eta,
                    "potentialIssueDate": potential_issue_date,
                    "recordedTimestamp": turn.turn_time.isoformat() if turn.turn_time else None,
                    "resolutionState": "unresolved",
                    "proposedProject": project,
                    "sourceExcerpt": excerpt,
                    "uncertaintyFlags": flags,
                    "reviewStatus": "needs_review",
                }
            )

    return actions, risks


def empty_review_status() -> dict[str, Any]:
    return {
        "totalCandidates": 0,
        "byState": {
            "needs_review": 0,
            "approved": 0,
            "rejected": 0,
            "deferred": 0,
            "created": 0,
            "expired": 0,
        },
    }


def review_status(actions: list[dict[str, Any]], risks: list[dict[str, Any]]) -> dict[str, Any]:
    candidates = actions + risks
    status = empty_review_status()
    status["totalCandidates"] = len(candidates)
    for candidate in candidates:
        state = candidate["reviewStatus"]
        status["byState"][state] += 1
    return status


def process_transcript(data: Any) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    if not isinstance(data, dict):
        add_error(errors, "invalid_json_shape", "The JSON root must be an object.")
        return {
            "source": None,
            "actionCandidates": [],
            "riskCandidates": [],
            "reviewStatus": empty_review_status(),
            "processingErrors": errors,
        }

    for key in REQUIRED_FIELDS:
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            add_error(errors, "missing_or_invalid_field", f"Required field '{key}' is missing or invalid.")

    source = {
        key: data.get(key) if isinstance(data.get(key), str) else None
        for key in REQUIRED_FIELDS
        if key != "transcriptText"
    }

    meeting_date: datetime | None = None
    meeting_value = data.get("meetingDateTime")
    if isinstance(meeting_value, str) and meeting_value.strip():
        try:
            meeting_date = datetime.fromisoformat(meeting_value.replace("Z", "+00:00"))
        except ValueError:
            add_error(errors, "invalid_meeting_datetime", "meetingDateTime is not a valid ISO-8601 datetime.")

    timezone: ZoneInfo | None = None
    timezone_value = data.get("timezone")
    if isinstance(timezone_value, str) and timezone_value.strip():
        try:
            timezone = ZoneInfo(timezone_value)
        except ZoneInfoNotFoundError:
            add_error(errors, "invalid_timezone", "The supplied timezone is not recognized.")

    source["speakerTurnCount"] = 0
    transcript = data.get("transcriptText")
    turns: list[SpeakerTurn] = []
    if isinstance(transcript, str) and transcript.strip():
        turns = parse_turns(transcript, timezone, meeting_date, errors)
    source["speakerTurnCount"] = len(turns)

    actions, risks = extract_candidates(turns, source)
    return {
        "source": source,
        "actionCandidates": actions,
        "riskCandidates": risks,
        "reviewStatus": review_status(actions, risks),
        "processingErrors": errors,
    }


def error_result(code: str, message: str) -> dict[str, Any]:
    return {
        "source": None,
        "actionCandidates": [],
        "riskCandidates": [],
        "reviewStatus": empty_review_status(),
        "processingErrors": [{"code": code, "message": message}],
    }


def discover_inputs(input_value: str) -> list[Path]:
    input_path = Path(input_value)
    if input_path.is_dir():
        return sorted(path for path in input_path.glob("*.json") if path.is_file())
    if input_path.is_file():
        return [input_path]
    return sorted(
        Path(match)
        for match in glob.glob(input_value, recursive=True)
        if Path(match).is_file() and Path(match).suffix.lower() == ".json"
    )


def output_filename(input_path: Path, used_names: set[str]) -> str:
    filename = f"{input_path.stem}_processed.json"
    if filename not in used_names:
        used_names.add(filename)
        return filename

    parent_name = re.sub(r"[^A-Za-z0-9_-]+", "_", input_path.parent.name).strip("_")
    filename = f"{input_path.stem}_{parent_name}_processed.json"
    suffix = 2
    while filename in used_names:
        filename = f"{input_path.stem}_{parent_name}_{suffix}_processed.json"
        suffix += 1
    used_names.add(filename)
    return filename


def process_file(input_path: Path) -> dict[str, Any]:
    try:
        data = json.loads(input_path.read_text(encoding="utf-8"))
    except OSError as exc:
        return error_result(
            "input_read_error",
            f"Could not read the input file: {exc.strerror or 'I/O error'}.",
        )
    except UnicodeDecodeError:
        return error_result("invalid_encoding", "The input file is not valid UTF-8.")
    except json.JSONDecodeError:
        return error_result("invalid_json", "The input file is not valid JSON.")
    return process_transcript(data)


def is_successful(result: dict[str, Any]) -> bool:
    failure_codes = {
        "input_read_error",
        "invalid_encoding",
        "invalid_json",
        "invalid_json_shape",
        "missing_or_invalid_field",
        "invalid_meeting_datetime",
        "invalid_timezone",
        "output_write_error",
    }
    return not any(
        error["code"] in failure_codes for error in result["processingErrors"]
    )


def markdown_summary(
    discovered_count: int,
    successful_count: int,
    failed_count: int,
    action_count: int,
    risk_count: int,
    file_results: list[dict[str, Any]],
) -> str:
    errors = [
        (item["input"], error)
        for item in file_results
        for error in item["result"]["processingErrors"]
    ]
    lines = [
        "# Meeting Transcript Processing Summary",
        "",
        f"- **Files discovered:** {discovered_count}",
        f"- **Files successfully processed:** {successful_count}",
        f"- **Failed files:** {failed_count}",
        f"- **Total action candidates:** {action_count}",
        f"- **Total risk candidates:** {risk_count}",
        f"- **Processing errors:** {len(errors)}",
        "",
        "## Per-file Results",
        "",
        "| Input file | Status | Actions | Risks |",
        "|---|---|---:|---:|",
    ]
    for item in file_results:
        result = item["result"]
        lines.append(
            f"| {item['input']} | {'Processed' if item['success'] else 'Failed'} "
            f"| {len(result['actionCandidates'])} | {len(result['riskCandidates'])} |"
        )
    lines.extend(["", "## Processing Errors", ""])
    if errors:
        for input_name, error in errors:
            message = error["message"].replace("|", "\\|").replace("\n", " ")
            lines.append(f"- **{input_name}** (`{error['code']}`): {message}")
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Batch-process meeting transcript JSON files into review-gated action "
            "and risk candidates."
        ),
        epilog=(
            "Examples:\n"
            "  %(prog)s --input Sample_Data/meeting_transcript.json --output-dir reports\n"
            "  %(prog)s --input 'Sample_Data/*.json' --output-dir reports\n"
            "  %(prog)s --input Sample_Data --output-dir reports --dry-run"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--input",
        required=True,
        help="A transcript JSON file, a directory of JSON files, or a glob pattern.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for per-transcript JSON outputs and processing_summary.md.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Process inputs and show the summary without writing any output files.",
    )
    args = parser.parse_args()

    input_files = discover_inputs(args.input)
    if not input_files:
        print(f"No JSON input files found for: {args.input}", file=sys.stderr)
        return 1

    file_results: list[dict[str, Any]] = []
    used_names: set[str] = set()
    successful_count = 0
    action_count = 0
    risk_count = 0

    for input_path in input_files:
        result = process_file(input_path)
        output_path = args.output_dir / output_filename(input_path, used_names)
        if not args.dry_run:
            try:
                args.output_dir.mkdir(parents=True, exist_ok=True)
                output_path.write_text(
                    json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
            except OSError as exc:
                add_error(
                    result["processingErrors"],
                    "output_write_error",
                    f"Could not write output file {output_path}: {exc.strerror or 'I/O error'}.",
                )

        success = is_successful(result)
        successful_count += int(success)
        action_count += len(result["actionCandidates"])
        risk_count += len(result["riskCandidates"])
        file_results.append(
            {"input": str(input_path), "output": str(output_path), "success": success, "result": result}
        )
        if args.dry_run:
            print(f"Would process: {input_path} -> {output_path}")
        else:
            state = "Processed" if success else "Failed"
            print(
                f"{state}: {input_path} -> {output_path} "
                f"(actions={len(result['actionCandidates'])}, risks={len(result['riskCandidates'])})"
            )

    summary = markdown_summary(
        len(input_files),
        successful_count,
        len(input_files) - successful_count,
        action_count,
        risk_count,
        file_results,
    )
    if args.dry_run:
        print("\nDRY RUN: no output files were written.\n")
        print(summary, end="")
    else:
        summary_path = args.output_dir / "processing_summary.md"
        try:
            args.output_dir.mkdir(parents=True, exist_ok=True)
            summary_path.write_text(summary, encoding="utf-8")
        except OSError as exc:
            print(
                f"Could not write summary report {summary_path}: {exc.strerror or 'I/O error'}.",
                file=sys.stderr,
            )
            return 1
        print(f"Summary: {summary_path}")

    return 0 if successful_count == len(input_files) else 1


if __name__ == "__main__":
    raise SystemExit(main())
