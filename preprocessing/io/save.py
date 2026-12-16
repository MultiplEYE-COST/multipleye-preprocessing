"""Functions for saving data."""

import json
from datetime import UTC, datetime
from pathlib import Path

import polars as pl
import pymovements as pm

from ..models.sid import Sid
from ..utils.column_nesting import unnest_frame_if_nested, unnest_if_nested
from ..utils.durations import durations_to_ms


def save_raw_data(sid: Sid, data: pm.Gaze) -> None:
    """
    Saves raw gaze data with calculated position and velocity in separate csv files per trial.

    Parameters
    ----------
    sid : Sid
        The session identifier.
    data : pm.Gaze
        The gaze data as a pymovements Gaze object.

    Notes
    -----
    Samples are unnested before saving if the pixel, position or velocity columns
    are still list-typed. Already unnested samples are accepted unchanged.
    """
    directory = sid.raw_data_dir
    directory.mkdir(parents=True, exist_ok=True)

    # Work on the samples frame directly. Gaze.clone() and Gaze.split() build
    # new Gaze objects, which emit a "no components could be inferred" warning
    # for already unnested samples.
    samples = unnest_frame_if_nested(
        data.samples,
        ["pixel", "position", "velocity"],
    )

    for (trial_id, stimulus), trial in samples.partition_by(
        ["trial", "stimulus"],
        as_dict=True,
        include_key=False,
    ).items():
        filename = f"{sid!s}_{trial_id}_{stimulus}_raw_data.csv"
        trial = trial.select(
            "time",
            "pixel_x",
            "pixel_y",
            "position_x",
            "position_y",
            "velocity_x",
            "velocity_y",
            "pupil",
            "page",
        )
        durations_to_ms(trial).write_csv(directory / filename)


def save_events_data(
    event_type: str,
    sid: Sid,
    split_column: str,
    name_columns: list[str],
    file_columns: list[str],
    data: pm.Gaze,
    directory: Path | None = None,
) -> None:
    """
    Saves events data (fixations or saccades) in separate csv files. The input is expected to be
    produced with pymovements.

    Parameters
    ----------
    event_type : str
        What type of event should be stored. Either "fixation" or "saccade".
    sid : Sid
        The session identifier.
    split_column : str
        What column to split the events data by. The function will create a separate file for each
        unique value in this column.
    name_columns : list of str
        Column values per split that should be included in the file name.
    file_columns : list of str
        Columns that should be included in the saved csv file.
    data : pm.Gaze
        The events data as a pymovements Gaze object.
    directory : Path | None, optional
        Target directory. If None, the default directory of the event type is used. This
        allows keeping an additional copy of the raw events, e.g. uncorrected fixations.
    """

    if event_type not in ["fixation", "saccade"]:
        raise ValueError(
            "Only fixations and saccades are currently supported as events."
        )

    if directory is None:
        directory = sid.fixations_dir if event_type == "fixation" else sid.saccades_dir
    directory.mkdir(parents=True, exist_ok=True)

    data_copy = data.clone()
    # The location column may already be unnested (e.g. when fixation correction ran before
    # saving), so only unnest it when it is still list-typed.
    unnest_if_nested(data_copy.events, data_copy.events.frame, ["location"])

    events = durations_to_ms(
        data_copy.events.frame.filter(pl.col("name") == event_type)
    )

    for group in events.partition_by(split_column):
        name = f"{sid!s}"
        for col in name_columns:
            if col not in group.columns:
                raise ValueError(f"Column {col} not found in events data.")
            name += f"_{group[col][0]}"

        name += f"_{event_type}.csv"

        df = group.select(file_columns)
        df.write_csv(directory / name)


def save_scanpaths(sid: Sid, data: pm.Gaze) -> None:
    """
    Saves scanpaths in separate csv files per trial.

    Parameters
    ----------
    sid : Sid
        The session identifier.
    data : pm.Gaze
        The gaze data as a pymovements Gaze object.
    """
    directory = sid.scanpaths_dir
    directory.mkdir(parents=True, exist_ok=True)

    new_data = data.clone()

    # Scanpaths only use the events frame, so the samples do not need to be
    # unnested here. Loaded event files are already flat.
    unnest_if_nested(new_data.events, new_data.events.frame, ["location"])

    trials = new_data.events.split(by="trial", as_dict=False)

    for trial in trials:
        df = trial.frame
        # drop all rows where there has been no aoi mapped
        # TODO: what to do about fixations were no aoi is mapped?
        df = df.filter(pl.col("char_idx").is_not_null())
        if df.is_empty():
            continue
        trial = df["trial"][0]
        stimulus = df["stimulus"][0]
        name = f"{sid!s}_{trial}_{stimulus}_scanpath.csv"

        df = df[
            "onset",
            "duration",
            "name",
            "location_x",
            "location_y",
            "char_idx",
            "char",
            "top_left_x",
            "top_left_y",
            "width",
            "height",
            "char_idx_in_line",
            "line_idx",
            "page",
            "unit_of_analysis_idx",
            "unit_of_analysis_idx_in_line",
            "unit_of_analysis",
        ]
        df = durations_to_ms(df)
        df.write_csv(directory / name)


def save_reading_measures(sid: Sid, data: pl.DataFrame) -> None:
    """
    Saves reading measures in separate csv files per trial.

    Parameters
    ----------
    sid : Sid
        The session identifier.
    data : pl.DataFrame
        The reading measures as a polars DataFrame.
    """
    directory = sid.reading_measures_dir
    directory.mkdir(parents=True, exist_ok=True)

    trials = data.partition_by(by="trial", as_dict=False)

    for trial in trials:
        trial_id = trial["trial"][0]
        stimulus = trial["stimulus"][0]
        name = f"{sid!s}_{trial_id}_{stimulus}_reading_measures.csv"
        trial = trial.drop("stimulus", "trial")
        trial.write_csv(directory / name)


def save_session_metadata(sid: Sid, gaze: pm.Gaze) -> None:
    """
    Saves session metadata in a json file and also saves the gaze object's metadata.

    Parameters
    ----------
    sid : Sid
        The session identifier.
    gaze : pm.Gaze
        The gaze data as a pymovements Gaze object.
    """
    metadata_directory = sid.metadata_dir
    metadata_directory.mkdir(parents=True, exist_ok=True)

    metadata = gaze._metadata
    if metadata is None:
        metadata = {}
        gaze._metadata = metadata
    metadata["datetime"] = str(
        metadata.get("datetime") or datetime.now(tz=UTC).isoformat()
    )

    # remove validations and calibrations because they are already saved in separate files
    metadata.pop("calibrations", None)
    metadata.pop("validations", None)

    with open(metadata_directory / "gaze_metadata.json", "w", encoding="utf8") as f:
        json.dump(metadata, f)

    gaze.save(
        metadata_directory,
        save_events=False,
        save_samples=False,
        save_calibrations=False,
        save_validations=False,
    )

    if gaze.validations is not None:
        validations = durations_to_ms(gaze.validations)
        validations.write_csv(metadata_directory / "validations.tsv", separator="\t")
        gaze.save_validations(metadata_directory / "validations.feather")

    if gaze.calibrations is not None:
        calibrations = durations_to_ms(gaze.calibrations)
        calibrations.write_csv(metadata_directory / "calibrations.tsv", separator="\t")
        gaze.save_calibrations(metadata_directory / "calibrations.feather")

    if gaze.messages is not None and not gaze.messages.is_empty():
        messages = durations_to_ms(gaze.messages)
        messages.write_csv(
            metadata_directory / "messages.csv",
            include_header=True,
        )
