"""Minimal generic data collection scaffolding for non-MultiplEYE datasets.

The base class owns the shared session construction and CSV gaze loading. A
dataset subclass only provides the dataset-specific input hooks:
session discovery, AOI loading and optional participant metadata.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import polars as pl
import pymovements as pm
import yaml

from ..config import settings
from ..io.load import load_gaze_data_from_csv
from ..models import GenericSid
from ..utils.logging import get_logger
from ..utils.text_direction import normalize_script_direction
from .session import Session
from .stimulus import LabConfig

__all__ = [
    "GenericDataCollection",
    "GenericStimulus",
    "RecordingSpec",
    "SessionSpec",
]

_DOCUMENTATION_DIRNAME = "documentation"
_METADATA_FORM_FILENAME = "metadata_form.yaml"
_LAB_CONFIG_FILENAME = "lab_config.yaml"


@dataclass(frozen=True)
class RecordingSpec:
    """One recording file belonging to a trial."""

    path: Path
    trial_id: str
    stimulus_id: str
    stimulus_name: str = ""


@dataclass
class SessionSpec:
    """Dataset-specific description of one session."""

    session_identifier: str
    participant_id: str
    recordings: list[RecordingSpec]


@dataclass
class GenericStimulus:
    """Minimal stimulus object carrying the normalized AOI table."""

    trial_id: str
    stimulus_name: str
    full_identifier: str
    text_stimulus: pm.stimulus.TextStimulus
    id: Any = ""
    name: str = ""
    type: str = "experiment"
    pages: list[Any] = field(default_factory=list)


class GenericDataCollection(ABC):
    """Base class for a dataset that is not MultiplEYE or MeRID.

    The base class provides metadata and lab configuration loading, session
    construction from :class:`SessionSpec` objects, gaze loading from
    pre-parsed CSV/TSV recordings and the shared preprocessing runner.

    A subclass only has to implement two hooks:

    ``discover_sessions``
        Return the sessions, participants and recording files. Each file gets a
        trial and stimulus identifier.
    ``load_aois``
        Return a normalized AOI table for one stimulus identifier.

    Optional hooks let a dataset add more information where available:
    ``load_participant_metadata``, ``load_item_metadata``,
    ``load_metadata_form``, ``load_lab_configuration`` and
    ``load_session_gaze``.

    Common CSV/TSV loading differences are configured with the class
    attributes ``time_column``, ``time_unit``, ``pixel_columns``,
    ``pupil_column``, ``page_label`` and ``read_csv_kwargs``.
    """

    dataset_type = "generic"
    default_language_code: str | None = None

    time_column = "time"
    time_unit = "ms"
    pixel_columns = ["x", "y"]
    pupil_column: str | None = None
    page_label = "page_1"
    read_csv_kwargs: dict[str, Any] = {}

    def __init__(
        self,
        data_root: Path | str,
        *,
        output_dir: Path | str | None = None,
        data_collection_name: str | None = None,
    ) -> None:
        self.data_root = Path(data_root)
        if not self.data_root.exists():
            raise FileNotFoundError(f"Data folder {self.data_root} does not exist.")

        self.data_collection_name = data_collection_name or self.data_root.name
        self.output_dir = (
            Path(output_dir) if output_dir is not None else settings.OUTPUT_DIR
        )
        self.logger = get_logger()

        self.metadata_form = self.load_metadata_form()
        self.lab_configuration = self.load_lab_configuration()
        self._apply_metadata_fields()

        self._aoi_cache: dict[str, pl.DataFrame] = {}
        self.participant_metadata = self.load_participant_metadata()
        self.item_metadata = self.load_item_metadata()

        specs = self.discover_sessions()
        if not specs:
            raise ValueError(
                f"No sessions found for {self.data_collection_name} in "
                f"{self.data_root}."
            )
        self.sessions: dict[str, Session] = {
            spec.session_identifier: self._build_session(spec) for spec in specs
        }
        self.skipped_sessions: dict[str, Session] = {}
        self.overview: dict[str, Any] = {}

    @classmethod
    def create_from_data_folder(
        cls,
        data_root: Path | str,
        *,
        output_dir: Path | str | None = None,
        data_collection_name: str | None = None,
    ) -> GenericDataCollection:
        """Create a collection from its data folder."""
        return cls(
            data_root,
            output_dir=output_dir,
            data_collection_name=data_collection_name,
        )

    # -- input hooks -----------------------------------------------------

    @abstractmethod
    def discover_sessions(self) -> list[SessionSpec]:
        """Return the sessions and their recording files."""
        raise NotImplementedError

    @abstractmethod
    def load_aois(self, stimulus_id: str) -> pl.DataFrame:
        """Load normalized AOIs for one stimulus identifier."""
        raise NotImplementedError

    def load_participant_metadata(self) -> dict[str, dict[str, Any]]:
        """Return optional participant metadata keyed by participant ID."""
        return {}

    def load_item_metadata(self) -> dict[str, dict[str, Any]]:
        """Return optional item metadata keyed by stimulus identifier."""
        return {}

    # -- metadata --------------------------------------------------------

    def _find_documentation_file(self, filename: str) -> Path:
        for base in (self.data_root / _DOCUMENTATION_DIRNAME, self.data_root):
            candidate = base / filename
            if candidate.exists():
                return candidate
        raise FileNotFoundError(
            f"Required documentation file '{filename}' not found in "
            f"{self.data_root / _DOCUMENTATION_DIRNAME} or {self.data_root}."
        )

    def load_metadata_form(self) -> dict[str, Any]:
        path = self._find_documentation_file(_METADATA_FORM_FILENAME)
        with open(path, encoding="utf8") as handle:
            data = yaml.safe_load(handle) or {}
        if not isinstance(data, dict):
            raise TypeError(f"Metadata form '{path}' must contain a mapping.")

        missing_sections = [
            section
            for section in ("administrative", "language_details")
            if not isinstance(data.get(section), dict)
        ]
        if missing_sections:
            raise ValueError(
                f"Metadata form '{path}' is missing section(s): "
                f"{', '.join(missing_sections)}."
            )

        administrative = data["administrative"]
        language_details = data["language_details"]
        missing_fields = []
        if not administrative.get("dataset_description"):
            missing_fields.append("administrative.dataset_description")
        if not administrative.get("institution"):
            missing_fields.append("administrative.institution")
        if not language_details.get("script_direction"):
            missing_fields.append("language_details.script_direction")
        if missing_fields:
            raise ValueError(
                f"Metadata form '{path}' is missing required field(s): "
                f"{', '.join(missing_fields)}."
            )
        return data

    def load_lab_configuration(self) -> LabConfig:
        path = self._find_documentation_file(_LAB_CONFIG_FILENAME)
        return LabConfig.load_generic(path)

    def _apply_metadata_fields(self) -> None:
        administrative = self.metadata_form.get("administrative", {})
        language_details = self.metadata_form.get("language_details", {})

        self.language = (
            language_details.get("language_code")
            or self.default_language_code
            or "unknown"
        )
        if not language_details.get("language_code"):
            self.logger.warning(
                "Metadata form has no 'language_details.language_code'; using %s.",
                self.language,
            )
        self.country = administrative.get("country") or ""
        self.city = administrative.get("city") or ""
        self.lab_number = administrative.get("lab_number") or 1
        self.year = administrative.get("year") or 0
        self.num_sessions = (
            administrative.get("number_of_et_sessions_per_participant") or 1
        )
        self.enlarge_aois = not settings.RUN_FIXATION_CORRECTION
        self.type = self.dataset_type

        self.script_direction = normalize_script_direction(
            language_details.get("script_direction") or "ltr"
        )
        self.lab_configuration.script_direction = self.script_direction

    # -- sessions --------------------------------------------------------

    def _build_session(self, spec: SessionSpec) -> Session:
        sid = GenericSid(
            identifier=spec.session_identifier,
            participant_id=str(spec.participant_id),
        )
        try:
            participant_id: int | str = int(spec.participant_id)
        except (TypeError, ValueError):
            participant_id = spec.participant_id

        session = Session(
            participant_id=participant_id,
            session_identifier=spec.session_identifier,
            is_pilot=False,
            session_folder_path=self.data_root,
            session_file_path=spec.recordings[0].path,
            session_file_name=spec.recordings[0].path.name,
            session_key=sid,
            tested_language=self.language,
        )
        session.recordings = list(spec.recordings)
        session.completed_stimuli_ids = [rec.trial_id for rec in spec.recordings]
        session.completed_stimuli_names = [rec.stimulus_id for rec in spec.recordings]
        session.stimuli = [self._build_stimulus(rec) for rec in spec.recordings]
        session.lab_config = self.lab_configuration
        session.participant_info = self.participant_metadata.get(
            str(spec.participant_id),
            {},
        )
        session.raw_data = True
        session.answers = False
        return session

    def _build_stimulus(self, recording: RecordingSpec) -> GenericStimulus:
        aois = self._get_aois(recording.stimulus_id)
        text_stimulus = pm.stimulus.TextStimulus(
            aois,
            aoi_column=settings.CHAR_IDX_COL,
            word_column="unit_of_analysis",
            start_x_column="top_left_x",
            start_y_column="top_left_y",
            width_column="width",
            height_column="height",
            page_column=settings.PAGE_COL,
            trial_column=settings.TRIAL_COL,
        )
        stimulus_name = recording.stimulus_name or recording.stimulus_id
        return GenericStimulus(
            trial_id=recording.trial_id,
            stimulus_name=stimulus_name,
            full_identifier=recording.stimulus_id,
            text_stimulus=text_stimulus,
            id=recording.stimulus_id,
            name=stimulus_name,
        )

    def _get_aois(self, stimulus_id: str) -> pl.DataFrame:
        if stimulus_id not in self._aoi_cache:
            self._aoi_cache[stimulus_id] = self.load_aois(stimulus_id)
        return self._aoi_cache[stimulus_id].clone()

    # -- gaze loading ----------------------------------------------------

    def load_session_gaze(self, session: Session) -> pm.Gaze:
        """Load normalized gaze samples for one session."""
        recordings = [
            (rec.path, rec.trial_id, rec.stimulus_id) for rec in session.recordings
        ]
        return load_gaze_data_from_csv(
            recordings,
            session.lab_config,
            str(session.sid),
            time_column=self.time_column,
            time_unit=self.time_unit,
            pixel_columns=list(self.pixel_columns),
            read_csv_kwargs=self.read_csv_kwargs,
            pupil_column=self.pupil_column,
            page=self.page_label,
        )

    # -- container helpers ----------------------------------------------

    def __iter__(self):
        return iter(self.sessions.values())

    def __getitem__(self, item: str) -> Session:
        return self.sessions[item]

    def __len__(self) -> int:
        return len(self.sessions)

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(data_collection_name="
            f"{self.data_collection_name!r}, sessions={len(self.sessions)})"
        )
