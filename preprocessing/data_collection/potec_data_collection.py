"""PoTeC data collection adapter.

PoTeC raw recordings are one parsed TSV per reader and text. One reader is a
session, one text is a trial. Word-level AOIs are converted to the normalized
AOI table used by the shared preprocessing stages.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import polars as pl

from ..utils.logging import get_logger
from .generic_data_collection import (
    GenericDataCollection,
    RecordingSpec,
    SessionSpec,
)

__all__ = ["PoTeCDataCollection"]

_RECORDING_FILENAME = re.compile(
    r"^reader(?P<subject_id>\d+)_(?P<text_id>[A-Za-z]+\d+)_raw_data\.tsv$",
)
_RECORDING_FOLDERS = ("raw_data", "eye-tracking-sessions")
_AOI_FOLDERS = (
    ("stimuli", "word_aoi_texts"),
    ("word_aoi_texts",),
    ("aoi",),
)


class PoTeCDataCollection(GenericDataCollection):
    """Data collection adapter for the Potsdam Textbook Corpus."""

    dataset_type = "PoTeC"
    default_language_code = "DE"

    time_column = "time"
    time_unit = "ms"
    pixel_columns = ["x", "y"]
    pupil_column = "pupil_diameter"
    page_label = "page_1"
    read_csv_kwargs: dict[str, Any] = {"separator": "\t"}

    def __init__(
        self,
        data_root: Path | str,
        *,
        output_dir: Path | str | None = None,
        data_collection_name: str | None = None,
    ) -> None:
        self.logger = get_logger()
        super().__init__(
            data_root,
            output_dir=output_dir,
            data_collection_name=data_collection_name,
        )

    # -- input hooks -----------------------------------------------------

    def discover_sessions(self) -> list[SessionSpec]:
        """Group PoTeC reader-text TSV files into reader sessions."""
        files: list[Path] = []
        for folder_name in _RECORDING_FOLDERS:
            folder = self.data_root / folder_name
            if folder.exists():
                files.extend(folder.rglob("reader*_raw_data.tsv"))
        if not files:
            searched = ", ".join(
                str(self.data_root / name) for name in _RECORDING_FOLDERS
            )
            raise FileNotFoundError(
                "No PoTeC recording files matching "
                "'reader<id>_<text_id>_raw_data.tsv' found. Searched: "
                f"{searched}."
            )

        recordings_by_reader: dict[str, dict[str, Path]] = defaultdict(dict)
        for path in sorted(files):
            match = _RECORDING_FILENAME.match(path.name)
            if match is None:
                continue
            subject_id = match.group("subject_id")
            text_id = match.group("text_id")
            existing = recordings_by_reader[subject_id].get(text_id)
            if existing is not None:
                raise ValueError(
                    f"Duplicate PoTeC recording for reader {subject_id}, text "
                    f"{text_id}: '{existing}' and '{path}'."
                )
            recordings_by_reader[subject_id][text_id] = path

        if not recordings_by_reader:
            raise FileNotFoundError(
                "No PoTeC recording files matched the expected filename pattern "
                "'reader<id>_<text_id>_raw_data.tsv'."
            )

        def _reader_sort_key(reader_id: str) -> tuple[int, str]:
            return (int(reader_id), reader_id)

        def _text_sort_key(text_id: str) -> tuple[str, int, str]:
            match = re.match(r"^([A-Za-z]+)(\d+)$", text_id)
            if match is None:
                return (text_id, 0, text_id)
            return (match.group(1), int(match.group(2)), text_id)

        sessions: list[SessionSpec] = []
        for subject_id in sorted(recordings_by_reader, key=_reader_sort_key):
            recordings = [
                RecordingSpec(
                    path=recordings_by_reader[subject_id][text_id],
                    trial_id=text_id,
                    stimulus_id=text_id,
                    stimulus_name=text_id,
                )
                for text_id in sorted(
                    recordings_by_reader[subject_id],
                    key=_text_sort_key,
                )
            ]
            sessions.append(
                SessionSpec(
                    session_identifier=f"reader{subject_id}",
                    participant_id=str(subject_id),
                    recordings=recordings,
                )
            )
        return sessions

    def _find_aoi_file(self, stimulus_id: str) -> Path:
        candidate_names = (
            f"word_aoi_{stimulus_id}.tsv",
            f"word_aoi_{stimulus_id}.csv",
            f"{stimulus_id}.tsv",
            f"{stimulus_id}.csv",
        )
        for folder_parts in _AOI_FOLDERS:
            folder = self.data_root.joinpath(*folder_parts)
            for candidate_name in candidate_names:
                candidate = folder / candidate_name
                if candidate.exists():
                    return candidate
        raise FileNotFoundError(
            f"No PoTeC word AOI file found for text '{stimulus_id}'. Expected "
            f"'word_aoi_{stimulus_id}.tsv' in one of: "
            + ", ".join(str(self.data_root.joinpath(*parts)) for parts in _AOI_FOLDERS)
            + "."
        )

    def _load_aois(self, stimulus_id: str) -> pl.DataFrame:
        path = self._find_aoi_file(stimulus_id)
        separator = "\t" if path.suffix.lower() == ".tsv" else ","
        df = pl.read_csv(path, separator=separator)

        start_end_columns = {"start_x", "start_y", "end_x", "end_y"}
        if start_end_columns.issubset(df.columns):
            df = df.with_columns(
                pl.col("start_x").cast(pl.Float64).alias("top_left_x"),
                pl.col("start_y").cast(pl.Float64).alias("top_left_y"),
                (pl.col("end_x") - pl.col("start_x")).cast(pl.Float64).alias("width"),
                (pl.col("end_y") - pl.col("start_y")).cast(pl.Float64).alias("height"),
            )
        else:
            required = {"top_left_x", "top_left_y", "width", "height"}
            missing = required.difference(df.columns)
            if missing:
                raise ValueError(
                    f"AOI file '{path}' must contain either start_x/start_y/"
                    f"end_x/end_y or top_left_x/top_left_y/width/height. "
                    f"Missing column(s): {', '.join(sorted(missing))}."
                )

        if "word" in df.columns:
            df = df.with_columns(pl.col("word").cast(pl.Utf8).alias("unit_of_analysis"))
        elif "unit_of_analysis" in df.columns:
            df = df.with_columns(pl.col("unit_of_analysis").cast(pl.Utf8))
        else:
            raise ValueError(
                f"AOI file '{path}' needs a 'word' or 'unit_of_analysis' column."
            )

        df = df.with_row_index("char_idx")
        if "char" not in df.columns:
            df = df.with_columns(
                pl.col("unit_of_analysis").str.slice(0, 1).alias("char")
            )
        if "line_idx" not in df.columns:
            line_values = sorted(df["top_left_y"].unique().to_list())
            line_map = {value: index for index, value in enumerate(line_values)}
            df = df.with_columns(
                pl.col("top_left_y")
                .replace_strict(line_map, return_dtype=pl.Int64)
                .alias("line_idx")
            )
        if "unit_of_analysis_idx" not in df.columns:
            df = df.with_columns(
                (pl.col("char_idx") + 1).cast(pl.Int64).alias("unit_of_analysis_idx")
            )
        if "char_idx_in_line" not in df.columns:
            df = df.with_columns(
                pl.col("char_idx").cast(pl.Int64).alias("char_idx_in_line")
            )
        if "unit_of_analysis_idx_in_line" not in df.columns:
            df = df.with_columns(
                pl.col("unit_of_analysis_idx")
                .cast(pl.Int64)
                .alias("unit_of_analysis_idx_in_line")
            )

        df = df.with_columns(
            pl.lit(self.page_label).alias("page"),
            pl.col("char_idx").cast(pl.Int64),
            pl.col("char").cast(pl.Utf8),
            pl.col("top_left_x").cast(pl.Float64),
            pl.col("top_left_y").cast(pl.Float64),
            pl.col("width").cast(pl.Float64),
            pl.col("height").cast(pl.Float64),
            pl.col("char_idx_in_line").cast(pl.Int64),
            pl.col("line_idx").cast(pl.Int64),
            pl.col("unit_of_analysis_idx").cast(pl.Int64),
            pl.col("unit_of_analysis_idx_in_line").cast(pl.Int64),
        )
        return df.select(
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
        )

    def _load_participant_metadata(self) -> dict[str, dict[str, Any]]:
        path = self.data_root / "participants" / "participant_data.tsv"
        if not path.exists():
            return {}
        try:
            df = pl.read_csv(path, separator="\t", infer_schema_length=100)
        except Exception as exc:
            self.logger.warning("Could not read participant metadata %s: %s", path, exc)
            return {}
        if "reader_id" not in df.columns:
            return {}
        metadata: dict[str, dict[str, Any]] = {}
        for row in df.to_dicts():
            reader_id = row.get("reader_id")
            if reader_id is None:
                continue
            metadata[str(reader_id)] = {
                key: value for key, value in row.items() if value is not None
            }
        return metadata
