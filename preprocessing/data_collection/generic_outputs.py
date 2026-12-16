"""Output writing for generic data collections.

The writers emit the same top-level overview sections and codebook package as
the MultiplEYE path. Only fields supported by the generic dataset are written;
the codebook availability table marks the remaining fields as unavailable.
"""

from __future__ import annotations

import math
import subprocess
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl
import pymovements as pm
import yaml

from ..config import settings
from ..metadata.codebook import (
    CODEBOOK_DIR,
    load_codebook_identity,
    write_codebook_outputs,
)
from ..metadata.schema import CodebookField, read_fields
from ..utils.eye_tracker import normalize_eye_tracker_name
from ..utils.logging import get_edf2asc_version, get_pipeline_info

__all__ = [
    "build_dataset_overview",
    "build_session_overview",
    "derive_availability",
    "write_generic_outputs",
]

_UNKNOWN = "unknown"


def _known_version(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() == _UNKNOWN:
        return None
    return text


def _get_pipeline_version() -> str | None:
    try:
        version, _ = get_pipeline_info()
    except (ImportError, KeyError, subprocess.SubprocessError):
        return None
    return _known_version(version)


def _processing_environment() -> dict[str, str | None]:
    try:
        _, pipeline_git = get_pipeline_info()
    except (ImportError, KeyError, subprocess.SubprocessError):
        pipeline_git = None
    python_version = (
        f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    )
    return {
        "pipeline_git": _known_version(pipeline_git),
        "pymovements_version": _known_version(getattr(pm, "__version__", None)),
        "edf2asc_version": _known_version(get_edf2asc_version()),
        "python_version": _known_version(python_version),
    }


def _is_available_value(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return True
    if isinstance(value, str):
        return bool(value.strip()) and value.strip().lower() != _UNKNOWN
    if isinstance(value, (list, tuple, dict)):
        return len(value) > 0
    if isinstance(value, float):
        return not math.isnan(value)
    return True


def _set_if_available(target: dict[str, Any], key: str, value: object) -> None:
    if _is_available_value(value):
        target[key] = value


def _lab_pair(lab_config: object, attr: str) -> tuple[object, object]:
    value = getattr(lab_config, attr, None)
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return value[0], value[1]
    return None, None


def _technical_setup(collection: object) -> dict[str, Any]:
    lab = collection.lab_configuration
    technical_form = collection.metadata_form.get("technical_setup", {}) or {}
    setup: dict[str, Any] = {}

    tracker_name = getattr(lab, "name_eye_tracker", None)
    _set_if_available(setup, "eye_tracker_name_raw", tracker_name)
    _set_if_available(
        setup,
        "eye_tracker_name",
        normalize_eye_tracker_name(tracker_name) if tracker_name else None,
    )
    for key in (
        "eye_tracker_manufacturer",
        "camera_system",
        "operating_system",
        "monitor_name",
        "monitor_resolution",
    ):
        _set_if_available(setup, key, technical_form.get(key))

    _set_if_available(
        setup, "sampling_frequency_hz", getattr(lab, "sampling_frequency_hz", None)
    )
    screen_w, screen_h = _lab_pair(lab, "screen_resolution")
    screen_cm_w, screen_cm_h = _lab_pair(lab, "screen_size_cm")
    image_w, image_h = _lab_pair(lab, "image_resolution")
    image_cm_w, image_cm_h = _lab_pair(lab, "image_size_cm")
    values = {
        "screen_resolution_width_px": screen_w,
        "screen_resolution_height_px": screen_h,
        "screen_size_width_cm": screen_cm_w,
        "screen_size_height_cm": screen_cm_h,
        "screen_distance_cm": getattr(lab, "screen_distance_cm", None),
        "image_resolution_width_px": image_w,
        "image_resolution_height_px": image_h,
        "image_size_width_cm": image_cm_w,
        "image_size_height_cm": image_cm_h,
    }
    for key, value in values.items():
        _set_if_available(setup, key, value)
    return setup


def _processing_config() -> dict[str, Any]:
    names = (
        "DETECTION_EYE",
        "FIXATION_METHOD",
        "FIXATION_MINIMUM_DURATION_MS",
        "FIXATION_VELOCITY_THRESHOLD",
        "FIXATION_DISPERSION_THRESHOLD",
        "FIXATION_INCLUDE_NAN",
        "SACCADE_METHOD",
        "SACCADE_MINIMUM_DURATION",
        "SACCADE_THRESHOLD",
        "SACCADE_THRESHOLD_FACTOR",
        "SACCADE_MINIMUM_THRESHOLD",
        "SACCADE_INCLUDE_NAN",
        "VELOCITY_ESTIMATION_METHOD",
        "VELOCITY_SMOOTHING_WINDOW_MS",
        "VELOCITY_POLYNOMIAL_DEGREE",
        "VELOCITY_PADDING",
        "TRACKED_EYE",
        "TRIAL_COLS",
        "TRIAL_COL",
        "PAGE_COL",
        "STIMULUS_COL",
        "WORD_IDX_COL",
        "CUSTOM_UOAS",
        "UOA_LEVEL",
        "CHAR_IDX_COL",
        "RUN_FIXATION_CORRECTION",
        "FIXATION_CORRECTION_ALGORITHM",
        "FIXATION_CORRECTION_KWARGS",
        "DATA_LOSS_MISSINGNESS_COLUMN",
    )
    config: dict[str, Any] = {}
    for name in names:
        value = getattr(settings, name, None)
        key = name.lower()
        _set_if_available(config, key, value)
    return config


def build_dataset_overview(collection: object) -> dict[str, Any]:
    """Build the generic dataset overview dictionary."""
    output_dir = Path(collection.output_dir)
    overview_path = output_dir / f"{collection.data_collection_name}_overview.yaml"

    administrative_form = collection.metadata_form.get("administrative", {}) or {}
    language_form = collection.metadata_form.get("language_details", {}) or {}
    sessions = list(collection.sessions.values())

    administrative: dict[str, Any] = {}
    _set_if_available(administrative, "title", collection.data_collection_name)
    _set_if_available(administrative, "dataset_type", collection.dataset_type)
    for key in (
        "dataset_description",
        "institution",
        "contact_name",
        "contact_email",
        "country",
        "city",
        "tested_language",
        "estimated_end_year",
    ):
        value = (
            collection.language
            if key == "tested_language"
            else administrative_form.get(key)
        )
        _set_if_available(administrative, key, value)
    _set_if_available(administrative, "script_direction", collection.script_direction)
    _set_if_available(administrative, "number_of_sessions", len(sessions))
    _set_if_available(administrative, "number_of_pilots", 0)
    _set_if_available(
        administrative,
        "number_of_et_sessions_per_participant",
        collection.num_sessions,
    )
    _set_if_available(
        administrative, "lab_number", administrative_form.get("lab_number")
    )

    language_details: dict[str, Any] = {}
    _set_if_available(language_details, "metadata_form_exists", True)
    for key in (
        "language_script",
        "language_family",
        "start_date_of_data_collection",
        "end_date_of_data_collection",
    ):
        _set_if_available(language_details, key, language_form.get(key))

    data_availability = {
        "raw_data_available": True,
        "fixations_available": any(
            getattr(session, "fixations", False) for session in sessions
        ),
        "saccades_available": any(
            getattr(session, "saccades", False) for session in sessions
        ),
        "reading_measures_available": any(
            getattr(session, "reading_measures", False) for session in sessions
        ),
    }

    processing: dict[str, Any] = {}
    _set_if_available(
        processing,
        "preprocessing_date",
        datetime.now(tz=UTC).strftime("%Y-%m-%d"),
    )
    _set_if_available(processing, "pipeline_version", _get_pipeline_version())

    codebook_info = load_codebook_identity()
    codebook: dict[str, Any] = {}
    if codebook_info:
        _set_if_available(codebook, "version", codebook_info.get("codebook_version"))
        _set_if_available(codebook, "credit", codebook_info.get("credit"))
        _set_if_available(codebook, "hash", codebook_info.get("hash"))

    overview: dict[str, Any] = {
        "administrative": administrative,
        "language_details": language_details,
        "data_availability": data_availability,
        "technical_setup": _technical_setup(collection),
        "processing": processing,
        "processing_environment": _processing_environment(),
        "processing_config": _processing_config(),
        "data_quality": {},
        "codebook": codebook,
    }

    overview_path.parent.mkdir(parents=True, exist_ok=True)
    with overview_path.open("w", encoding="utf8") as handle:
        yaml.dump(overview, handle, sort_keys=False)
    return overview


def _trial_loss_map(session: object) -> dict[tuple[str, str], float]:
    table = getattr(session, "_per_trial_data_loss", None)
    if not isinstance(table, pl.DataFrame) or table.is_empty():
        return {}
    required = {"trial", "stimulus", "data_loss_ratio"}
    if not required.issubset(table.columns):
        return {}
    result: dict[tuple[str, str], float] = {}
    for row in table.select("trial", "stimulus", "data_loss_ratio").to_dicts():
        ratio = row.get("data_loss_ratio")
        if ratio is None:
            continue
        result[(str(row["trial"]), str(row["stimulus"]))] = round(
            float(ratio),
            3,
        )
    return result


def _build_trials(session: object) -> list[dict[str, Any]]:
    loss_map = _trial_loss_map(session)
    trials: list[dict[str, Any]] = []
    for number, recording in enumerate(session.recordings, start=1):
        trial: dict[str, Any] = {
            "trial_id": recording.trial_id,
            "trial_number": number,
            "stimulus_id": recording.stimulus_id,
            "stimulus_name": recording.stimulus_name or recording.stimulus_id,
            "text_id": recording.stimulus_id,
            "is_practice": False,
        }
        ratio = loss_map.get((str(recording.trial_id), str(recording.stimulus_id)))
        if ratio is not None:
            trial["data_loss_ratio"] = ratio
        trials.append(trial)
    return trials


def build_session_overview(collection: object, session: object) -> dict[str, Any]:
    """Build the generic session overview dictionary and write it as YAML."""
    administrative: dict[str, Any] = {
        "participant_id": session.participant_id,
        "session_identifier": session.session_identifier,
        "is_pilot": session.is_pilot,
    }
    if collection.year:
        administrative["year_of_data_collection"] = collection.year

    data_quality: dict[str, Any] = {}
    _set_if_available(
        data_quality,
        "session_total_data_loss_ratio",
        getattr(session, "_measure_total_data_loss_ratio", None),
    )
    _set_if_available(
        data_quality,
        "session_blink_loss_ratio",
        getattr(session, "_measure_blink_loss_ratio", None),
    )

    experiment_procedure: dict[str, Any] = {}
    _set_if_available(
        experiment_procedure,
        "num_completed_trials",
        len(session.recordings),
    )

    participant = (
        dict(session.participant_info)
        if isinstance(session.participant_info, dict)
        else {}
    )
    overview: dict[str, Any] = {
        "administrative": administrative,
        "participant": participant,
        "technical_setup": _technical_setup(collection),
        "tracking": {},
        "calibration_validation": {},
        "data_quality": data_quality,
        "experiment_procedure": experiment_procedure,
        "trials": _build_trials(session),
        "comprehension": {},
        "data_formats": {
            "raw_data": bool(getattr(session, "raw_data", False)),
            "fixations": bool(getattr(session, "fixations", False)),
            "saccades": bool(getattr(session, "saccades", False)),
            "reading_measures": bool(getattr(session, "reading_measures", False)),
            "answers": bool(getattr(session, "answers", False)),
        },
    }

    overview_dir = (
        Path(collection.output_dir)
        / settings.METADATA_FOLDER
        / session.session_identifier
    )
    overview_dir.mkdir(parents=True, exist_ok=True)
    overview_path = overview_dir / f"{session.session_identifier}_overview.yaml"
    with overview_path.open("w", encoding="utf8") as handle:
        yaml.dump(overview, handle, sort_keys=False)
    return overview


_MAP_PARTICIPANT_FIELDS = {
    "gender": "pq_gender",
    "age": "pq_age",
    "glasses": "pq_eyewear",
    "alcohol": "pq_alcohol_yesterday",
}


def _build_participant_records(collection: object) -> list[dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    for session in collection.sessions.values():
        pid = str(session.participant_id)
        record = records.setdefault(
            pid,
            {
                "participant_id": pid,
                "source_pids": [],
                "session_ids": [],
            },
        )
        if pid not in record["source_pids"]:
            record["source_pids"].append(pid)
        record["session_ids"].append(session.session_identifier)

        metadata = collection.participant_metadata.get(pid, {})
        for source_key, codebook_key in _MAP_PARTICIPANT_FIELDS.items():
            if codebook_key in record:
                continue
            value = metadata.get(source_key)
            if not _is_available_value(value):
                continue
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            record[codebook_key] = value
    return [records[pid] for pid in sorted(records)]


def _participants_csv_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in records:
        row: dict[str, Any] = {}
        for key, value in record.items():
            if isinstance(value, list):
                row[key] = "; ".join(str(item) for item in value)
            else:
                row[key] = value
        rows.append(row)
    return rows


def _build_item_records(collection: object) -> list[dict[str, Any]]:
    items: dict[str, dict[str, Any]] = {}
    participants: dict[str, set[str]] = defaultdict(set)
    trials: dict[str, int] = defaultdict(int)
    language_form = collection.metadata_form.get("language_details", {}) or {}

    for session in collection.sessions.values():
        for recording in session.recordings:
            stimulus_id = recording.stimulus_id
            record = items.get(stimulus_id)
            if record is None:
                aois = collection._get_aois(stimulus_id)
                num_words = aois.height
                if "unit_of_analysis" in aois.columns:
                    num_chars = sum(
                        len(str(word))
                        for word in aois["unit_of_analysis"].to_list()
                        if word is not None
                    )
                else:
                    num_chars = None
                num_screens = (
                    aois["page"].n_unique() if "page" in aois.columns else None
                )
                record = {
                    "data_collection_name": collection.data_collection_name,
                    "text_id": stimulus_id,
                    "stimulus_id": stimulus_id,
                    "stimulus_name": recording.stimulus_name or stimulus_id,
                    "tested_language": collection.language,
                    "stimulus_role": "experiment",
                    "num_words": num_words,
                    "num_chars": num_chars,
                    "num_screens": num_screens,
                }
                _set_if_available(
                    record,
                    "language_script",
                    language_form.get("language_script"),
                )
                items[stimulus_id] = record
            participants[stimulus_id].add(str(session.participant_id))
            trials[stimulus_id] += 1

    records: list[dict[str, Any]] = []
    for stimulus_id, record in items.items():
        record["num_participants"] = len(participants[stimulus_id])
        record["num_trials"] = trials[stimulus_id]
        records.append(record)
    return records


def _write_participants(
    collection: object,
    records: list[dict[str, Any]],
) -> None:
    output_dir = Path(collection.output_dir)
    metadata_dir = output_dir / settings.METADATA_FOLDER
    metadata_dir.mkdir(parents=True, exist_ok=True)

    with (metadata_dir / "participants.yaml").open(
        "w",
        encoding="utf8",
    ) as handle:
        yaml.dump({"participants": records}, handle, sort_keys=False)

    csv_rows = _participants_csv_rows(records)
    if csv_rows:
        pl.DataFrame(csv_rows, strict=False).write_csv(output_dir / "participants.csv")
    else:
        (output_dir / "participants.csv").write_text("", encoding="utf8")


def _write_items(collection: object, records: list[dict[str, Any]]) -> None:
    output_dir = Path(collection.output_dir)
    metadata_dir = output_dir / settings.METADATA_FOLDER
    metadata_dir.mkdir(parents=True, exist_ok=True)

    with (metadata_dir / "items.yaml").open("w", encoding="utf8") as handle:
        yaml.dump({"items": records}, handle, sort_keys=False)

    if records:
        pl.DataFrame(records, strict=False).write_csv(metadata_dir / "items.csv")
    else:
        (metadata_dir / "items.csv").write_text("", encoding="utf8")


def _path_has_value(root: object, path: str) -> bool:
    parts = path.split(".")

    def _walk(current: object, index: int) -> bool:
        if index == len(parts):
            return _is_available_value(current)
        segment = parts[index]
        is_list = segment.endswith("[]")
        key = segment[:-2] if is_list else segment
        if not isinstance(current, dict) or key not in current:
            return False
        value = current[key]
        if is_list:
            if not isinstance(value, list) or not value:
                return False
            return any(_walk(item, index + 1) for item in value)
        return _walk(value, index + 1)

    return _walk(root, 0)


def _field_available(
    field: CodebookField,
    dataset_overview: dict[str, Any],
    session_overviews: list[dict[str, Any]],
    participants: list[dict[str, Any]],
    items: list[dict[str, Any]],
) -> bool:
    if field.view_level == "dataset":
        return _path_has_value(dataset_overview, field.yaml_path)
    if field.view_level == "session":
        return any(
            _path_has_value(overview, field.yaml_path) for overview in session_overviews
        )
    if field.view_level == "trial":
        return any(
            _path_has_value(overview, field.yaml_path) for overview in session_overviews
        )
    if field.view_level == "participant":
        return _path_has_value(
            {"participants": participants},
            field.yaml_path,
        )
    if field.view_level == "item":
        return _path_has_value({"items": items}, field.yaml_path)
    return False


def derive_availability(
    dataset_overview: dict[str, Any],
    session_overviews: list[dict[str, Any]],
    participants: list[dict[str, Any]],
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Derive codebook availability overrides from emitted generic outputs."""
    fields = read_fields(CODEBOOK_DIR / "fields.csv")
    explicit = dict(settings.AVAILABILITY_OVERRIDES or {})
    availability: dict[str, Any] = dict(explicit)
    for field in fields:
        if field.variable_id in explicit:
            continue
        if not _field_available(
            field,
            dataset_overview,
            session_overviews,
            participants,
            items,
        ):
            availability[field.variable_id] = ("false", "missing_source")
    return availability


def write_generic_outputs(collection: object) -> None:
    """Write overviews, participant/item outputs and the codebook package."""
    dataset_overview = build_dataset_overview(collection)
    session_overviews = [
        build_session_overview(collection, session)
        for session in collection.sessions.values()
    ]
    participants = _build_participant_records(collection)
    items = _build_item_records(collection)
    _write_participants(collection, participants)
    _write_items(collection, items)

    availability = derive_availability(
        dataset_overview,
        session_overviews,
        participants,
        items,
    )
    environment = _processing_environment()
    environment["pipeline_version"] = _get_pipeline_version()
    write_codebook_outputs(
        collection.output_dir,
        environment,
        availability=availability,
    )
