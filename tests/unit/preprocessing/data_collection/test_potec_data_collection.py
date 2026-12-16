"""Tests for the PoTeC data collection adapter and generic CSV loading."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from preprocessing.data_collection import PoTeCDataCollection


def _write_potec_files(root: Path) -> Path:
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
                    "contact_name": None,
                    "contact_email": None,
                    "estimated_end_year": None,
                    "number_of_et_sessions_per_participant": 1,
                },
                "language_details": {
                    "language_code": "DE",
                    "script_direction": "ltr",
                    "language_script": "Latin",
                    "language_family": "Germanic",
                    "start_date_of_data_collection": None,
                    "end_date_of_data_collection": None,
                },
                "technical_setup": {
                    "eye_tracker_manufacturer": "SR Research Ltd.",
                    "camera_system": None,
                    "operating_system": None,
                    "monitor_resolution": "1680x1050",
                    "monitor_name": None,
                },
            }
        ),
        encoding="utf-8",
    )

    raw = root / "raw_data"
    raw.mkdir(parents=True, exist_ok=True)
    header = "time\tx\ty\tpupil_diameter\tother\tdots\n"
    (raw / "reader0_b0_raw_data.tsv").write_text(
        header + "0\t80.0\t21.0\t3.0\t0\t0\n1\t81.0\t22.0\t3.0\t0\t0\n",
        encoding="utf-8",
    )
    (raw / "reader0_b1_raw_data.tsv").write_text(
        header + "0\t100.0\t30.0\t3.0\t0\t0\n1\t101.0\t31.0\t3.0\t0\t0\n",
        encoding="utf-8",
    )
    (raw / "reader1_b0_raw_data.tsv").write_text(
        header + "0\t200.0\t40.0\t3.0\t0\t0\n1\t201.0\t41.0\t3.0\t0\t0\n",
        encoding="utf-8",
    )

    aoi_dir = root / "stimuli" / "word_aoi_texts"
    aoi_dir.mkdir(parents=True, exist_ok=True)
    aoi_header = "aoi_type\taoi\tstart_x\tstart_y\tend_x\tend_y\tword\n"
    (aoi_dir / "word_aoi_b0.tsv").write_text(
        aoi_header
        + "0 RECTANGLE\t1\t80\t21\t115\t99\tUm\n"
        + "0 RECTANGLE\t2\t115\t21\t169\t99\tdas\n",
        encoding="utf-8",
    )
    (aoi_dir / "word_aoi_b1.tsv").write_text(
        aoi_header + "0 RECTANGLE\t1\t100\t21\t140\t99\tText\n",
        encoding="utf-8",
    )

    participants = root / "participants"
    participants.mkdir(parents=True, exist_ok=True)
    (participants / "participant_data.tsv").write_text(
        "reader_id\tage\tgender\n0\t26\tfemale\n1\t31\tmale\n",
        encoding="utf-8",
    )
    return root


@pytest.fixture
def potec_dataset(tmp_path: Path) -> Path:
    return _write_potec_files(tmp_path / "PoTeC")


def test_discover_sessions_groups_reader_text_files(
    potec_dataset: Path,
    tmp_path: Path,
) -> None:
    collection = PoTeCDataCollection(
        potec_dataset,
        output_dir=tmp_path / "out",
        data_collection_name="PoTeC",
    )

    assert list(collection.sessions) == ["reader0", "reader1"]
    reader0 = collection.sessions["reader0"]
    assert reader0.participant_id == 0
    assert str(reader0.sid) == "reader0"
    assert reader0.sid.pid == "0"
    assert [rec.trial_id for rec in reader0.recordings] == ["b0", "b1"]
    assert reader0.completed_stimuli_ids == ["b0", "b1"]
    assert reader0.tested_language == "DE"
    assert collection.language == "DE"
    assert collection.script_direction == "ltr"
    assert collection.lab_configuration.sampling_frequency_hz == 1000
    assert collection.participant_metadata["0"]["age"] == 26.0


def test_load_session_gaze_adds_trial_columns(
    potec_dataset: Path, tmp_path: Path
) -> None:
    collection = PoTeCDataCollection(
        potec_dataset,
        output_dir=tmp_path / "out",
        data_collection_name="PoTeC",
    )

    session = collection.sessions["reader0"]
    gaze = collection.load_session_gaze(session)

    assert gaze.samples.height == 4
    assert gaze.trial_columns == ["trial", "stimulus", "page"]
    assert gaze.samples["trial"].to_list() == ["b0", "b0", "b1", "b1"]
    assert gaze.samples["stimulus"].to_list() == ["b0", "b0", "b1", "b1"]
    assert gaze.samples["page"].to_list() == ["page_1"] * 4
    assert "pixel" in gaze.samples.columns
    assert gaze.experiment.sampling_rate == 1000
    assert gaze.experiment.screen.resolution == (1680, 1050)


def test_word_aois_are_normalized(potec_dataset: Path, tmp_path: Path) -> None:
    collection = PoTeCDataCollection(
        potec_dataset,
        output_dir=tmp_path / "out",
        data_collection_name="PoTeC",
    )

    aois = collection._get_aois("b0")

    assert aois.columns == [
        "char_idx",
        "char",
        "top_left_x",
        "top_left_y",
        "width",
        "height",
        "char_idx_in_line",
        "line_idx",
        "page",
        "unit_of_analysis",
        "unit_of_analysis_idx",
        "unit_of_analysis_idx_in_line",
    ]
    assert aois["top_left_x"].to_list() == [80.0, 115.0]
    assert aois["width"].to_list() == [35.0, 54.0]
    assert aois["height"].to_list() == [78.0, 78.0]
    assert aois["unit_of_analysis"].to_list() == ["Um", "das"]
    assert aois["unit_of_analysis_idx"].to_list() == [1, 2]
    assert aois["page"].to_list() == ["page_1", "page_1"]
    assert aois["line_idx"].to_list() == [0, 0]

    stimuli = collection.sessions["reader0"].stimuli
    assert [stimulus.trial_id for stimulus in stimuli] == ["b0", "b1"]
    assert stimuli[0].text_stimulus.aois.height == 2


def test_missing_metadata_raises(tmp_path: Path) -> None:
    root = tmp_path / "PoTeC"
    (root / "raw_data").mkdir(parents=True)
    with pytest.raises(FileNotFoundError, match="metadata_form.yaml"):
        PoTeCDataCollection(root, output_dir=tmp_path / "out")


def test_missing_recording_folder_raises(potec_dataset: Path, tmp_path: Path) -> None:
    raw = potec_dataset / "raw_data"
    for path in raw.iterdir():
        path.unlink()
    raw.rmdir()

    with pytest.raises(FileNotFoundError, match="No PoTeC recording files"):
        PoTeCDataCollection(potec_dataset, output_dir=tmp_path / "out")


def test_duplicate_recording_raises(potec_dataset: Path, tmp_path: Path) -> None:
    sessions = potec_dataset / "eye-tracking-sessions"
    sessions.mkdir()
    (sessions / "reader0_b0_raw_data.tsv").write_text(
        "time\tx\ty\n0\t1.0\t2.0\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Duplicate PoTeC recording"):
        PoTeCDataCollection(potec_dataset, output_dir=tmp_path / "out")
