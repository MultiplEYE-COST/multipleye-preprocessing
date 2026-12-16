"""Tests for the generic/PoTeC preprocessing runner."""

from __future__ import annotations

import math
from pathlib import Path

import polars as pl
import pytest
import yaml

from preprocessing.config import settings
from preprocessing.data_collection import PoTeCDataCollection
from preprocessing.scripts.run_generic_preprocessing import (
    _collection_class,
    _weighted_data_loss_ratio,
    run_generic_preprocessing,
)
from preprocessing.scripts.run_preprocessing import run_preprocessing


def _write_runnable_potec_dataset(root: Path) -> Path:
    documentation = root / "documentation"
    documentation.mkdir(parents=True, exist_ok=True)
    (documentation / "lab_config.yaml").write_text(
        yaml.safe_dump(
            {
                "name_eye_tracker": "EyeLink II",
                "sampling_frequency_hz": 1000,
                "screen_resolution_px": [1680, 1050],
                "screen_size_cm": [47.5, 30],
                "screen_distance_cm": 65,
                "image_resolution_px": [1680, 1050],
                "image_size_cm": [47.5, 30],
            }
        ),
        encoding="utf-8",
    )
    (documentation / "metadata_form.yaml").write_text(
        yaml.safe_dump(
            {
                "administrative": {
                    "dataset_description": "Tiny PoTeC test dataset.",
                    "institution": "University of Potsdam",
                    "number_of_et_sessions_per_participant": 1,
                },
                "language_details": {
                    "language_code": "DE",
                    "script_direction": "ltr",
                    "language_script": "Latin",
                    "language_family": "Germanic",
                },
                "technical_setup": {
                    "eye_tracker_manufacturer": "SR Research Ltd.",
                    "monitor_resolution": "1680x1050",
                },
            }
        ),
        encoding="utf-8",
    )

    rows: list[tuple[int, float, float, float]] = []
    time = 0
    for index in range(300):
        rows.append(
            (
                time,
                90.0 + 0.2 * math.sin(index / 10),
                60.0 + 0.2 * math.cos(index / 10),
                3.0,
            )
        )
        time += 1
    for index in range(20):
        rows.append((time, 90.0 + 55.0 * (index + 1) / 20, 60.0 + 0.1 * index, 3.0))
        time += 1
    for index in range(300):
        rows.append(
            (
                time,
                145.0 + 0.2 * math.sin(index / 10),
                60.0 + 0.2 * math.cos(index / 10),
                3.0,
            )
        )
        time += 1

    raw = root / "raw_data"
    raw.mkdir(parents=True, exist_ok=True)
    header = "time\tx\ty\tpupil_diameter\tother\tdots\n"
    (raw / "reader0_b0_raw_data.tsv").write_text(
        header + "".join(f"{t}\t{x}\t{y}\t{pupil}\t0\t0\n" for t, x, y, pupil in rows),
        encoding="utf-8",
    )

    aoi_dir = root / "stimuli" / "word_aoi_texts"
    aoi_dir.mkdir(parents=True, exist_ok=True)
    (aoi_dir / "word_aoi_b0.tsv").write_text(
        "aoi_type\taoi\tstart_x\tstart_y\tend_x\tend_y\tword\n"
        "0 RECTANGLE\t1\t80\t21\t115\t99\tUm\n"
        "0 RECTANGLE\t2\t115\t21\t169\t99\tdas\n",
        encoding="utf-8",
    )

    participants = root / "participants"
    participants.mkdir(parents=True, exist_ok=True)
    (participants / "participant_data.tsv").write_text(
        "reader_id\tage\tgender\tglasses\talcohol\n0\t26\tfemale\tyes\tno\n",
        encoding="utf-8",
    )
    return root


@pytest.fixture
def generic_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    output_dir = tmp_path / "out"
    monkeypatch.setitem(settings.__dict__, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(settings, "RUN_FIXATION_CORRECTION", False)
    monkeypatch.setattr(settings, "RUN_FIXATION_DETECTION", True)
    monkeypatch.setattr(settings, "RUN_SACCADE_DETECTION", True)
    monkeypatch.setattr(settings, "RUN_READING_MEASURES", True)
    return output_dir


def test_collection_class_registry() -> None:
    assert _collection_class("PoTeC") is PoTeCDataCollection
    with pytest.raises(ValueError, match="Unsupported generic experiment type"):
        _collection_class("UnknownDataset")


def test_generic_runner_writes_potec_outputs(
    tmp_path: Path,
    generic_settings: Path,
) -> None:
    root = _write_runnable_potec_dataset(tmp_path / "PoTeC")
    collection = PoTeCDataCollection(
        root,
        output_dir=generic_settings,
        data_collection_name="PoTeC",
    )

    run_generic_preprocessing(collection)

    session_dir = "reader0"
    assert (
        generic_settings / "raw_data" / session_dir / "reader0_b0_b0_raw_data.csv"
    ).exists()
    assert (
        generic_settings / "fixations" / session_dir / "reader0_b0_b0_fixation.csv"
    ).exists()
    assert (
        generic_settings / "saccades" / session_dir / "reader0_b0_b0_saccade.csv"
    ).exists()
    assert (generic_settings / "metadata" / session_dir / "gaze_metadata.json").exists()

    scanpath = pl.read_csv(
        generic_settings / "scanpaths" / session_dir / "reader0_b0_b0_scanpath.csv"
    )
    assert scanpath.height == 2
    assert "unit_of_analysis_idx" in scanpath.columns
    assert scanpath["unit_of_analysis"].to_list() == ["Um", "das"]

    reading_measures = pl.read_csv(
        generic_settings
        / "reading_measures"
        / session_dir
        / "reader0_b0_b0_reading_measures.csv"
    )
    assert reading_measures.height == 2
    assert "FFD" in reading_measures.columns
    assert collection.sessions["reader0"].reading_measures is True

    dataset_overview = yaml.safe_load(
        (generic_settings / "PoTeC_overview.yaml").read_text(encoding="utf-8")
    )
    assert dataset_overview["administrative"]["title"] == "PoTeC"
    assert dataset_overview["administrative"]["tested_language"] == "DE"
    assert dataset_overview["data_availability"]["raw_data_available"] is True
    assert dataset_overview["data_availability"]["reading_measures_available"] is True
    assert dataset_overview["technical_setup"]["sampling_frequency_hz"] == 1000

    session_overview = yaml.safe_load(
        (
            generic_settings / "metadata" / session_dir / "reader0_overview.yaml"
        ).read_text(encoding="utf-8")
    )
    assert session_overview["administrative"]["session_identifier"] == "reader0"
    assert session_overview["data_quality"]["session_total_data_loss_ratio"] == 0.0
    assert session_overview["trials"] == [
        {
            "trial_id": "b0",
            "trial_number": 1,
            "stimulus_id": "b0",
            "stimulus_name": "b0",
            "text_id": "b0",
            "is_practice": False,
            "data_loss_ratio": 0.0,
        }
    ]
    assert session_overview["data_formats"]["reading_measures"] is True

    participants_yaml = yaml.safe_load(
        (generic_settings / "metadata" / "participants.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert participants_yaml["participants"] == [
        {
            "participant_id": "0",
            "source_pids": ["0"],
            "session_ids": ["reader0"],
            "pq_gender": "female",
            "pq_age": 26,
            "pq_eyewear": "yes",
            "pq_alcohol_yesterday": "no",
        }
    ]

    items_yaml = yaml.safe_load(
        (generic_settings / "metadata" / "items.yaml").read_text(encoding="utf-8")
    )
    item = items_yaml["items"][0]
    assert item["text_id"] == "b0"
    assert item["stimulus_id"] == "b0"
    assert item["num_words"] == 2
    assert item["num_chars"] == 5
    assert item["num_screens"] == 1
    assert item["num_participants"] == 1
    assert item["num_trials"] == 1

    availability = pl.read_csv(
        generic_settings / "codebook" / "availability.csv",
        schema_overrides={"available": pl.Utf8},
    )
    by_id = {row["variable_id"]: row for row in availability.to_dicts()}
    assert by_id["trial.trial_id"]["available"] == "true"
    assert by_id["item.text_id"]["available"] == "true"
    assert by_id["participant.pq_gender"]["available"] == "true"
    assert by_id["trial.answers.question_id"]["available"] == "false"
    assert by_id["trial.answers.question_id"]["reason"] == "missing_source"
    assert (
        by_id["session.comprehension.avg_comprehension_score"]["available"] == "false"
    )
    assert (
        by_id["session.comprehension.avg_comprehension_score"]["reason"]
        == "missing_source"
    )
    assert (
        generic_settings / "codebook" / "generated" / "codebook_bundle.zip"
    ).exists()


def test_generic_runner_skips_reading_measures_when_disabled(
    tmp_path: Path,
    generic_settings: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "RUN_READING_MEASURES", False)
    root = _write_runnable_potec_dataset(tmp_path / "PoTeC")
    collection = PoTeCDataCollection(
        root,
        output_dir=generic_settings,
        data_collection_name="PoTeC",
    )

    run_generic_preprocessing(collection)

    assert collection.sessions["reader0"].reading_measures is False
    assert not list((generic_settings / "reading_measures").glob("**/*.csv"))


def test_run_preprocessing_dispatches_potec(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _write_runnable_potec_dataset(tmp_path / "PoTeC")
    output_dir = tmp_path / "out"
    config_path = tmp_path / "potec_settings.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "data_collection_name": "PoTeC",
                "experiment_type": "PoTeC",
                "run_fixation_correction": False,
            }
        ),
        encoding="utf-8",
    )
    settings_state = settings.__dict__.copy()
    monkeypatch.setitem(settings.__dict__, "DATASET_DIR", root)
    monkeypatch.setitem(settings.__dict__, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(settings, "RUN_FIXATION_CORRECTION", False)
    try:
        run_preprocessing(str(config_path))
    finally:
        settings.__dict__.clear()
        settings.__dict__.update(settings_state)

    assert (output_dir / "PoTeC_overview.yaml").exists()
    assert (output_dir / "codebook" / "availability.csv").exists()
    assert (output_dir / "raw_data" / "reader0").exists()


def test_weighted_data_loss_ratio_ignores_inter_file_gaps() -> None:
    per_trial = pl.DataFrame(
        {
            "trial": ["b0", "b1"],
            "stimulus": ["b0", "b1"],
            "data_loss_ratio": [0.0, 0.5],
        }
    )
    samples = pl.DataFrame(
        {
            "trial": ["b0"] * 3 + ["b1"],
            "stimulus": ["b0"] * 3 + ["b1"],
        }
    )

    assert _weighted_data_loss_ratio(per_trial, samples) == 0.125
    assert _weighted_data_loss_ratio(None, samples) is None
    assert _weighted_data_loss_ratio(per_trial.head(0), samples) is None
