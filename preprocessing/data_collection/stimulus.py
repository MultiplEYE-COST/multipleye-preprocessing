import importlib
import json
import warnings
from dataclasses import dataclass, field
from glob import glob
from pathlib import Path
from typing import Literal

import polars as pl
import pymovements as pm
import yaml
from pymovements.stimulus import TextStimulus

from ..config import settings
from ..mapping.aoi import enlarge_aois as _enlarge_aois
from ..utils.data_path_utils import (
    _ci_resolve,
    find_metadata_form,
    load_metadata_form,
)
from ..utils.logging import get_logger
from ..utils.text_direction import normalize_script_direction

logger = get_logger()

warnings.filterwarnings(
    "ignore",
    message=r"Data Validation extension is not supported.*",
    category=UserWarning,
    module=r"openpyxl.*",
)

NAMES = [
    "PopSci_MultiplEYE",
    "Ins_HumanRights",
    "Ins_LearningMobility",
    "Lit_Alchemist",
    "Lit_MagicMountain",
    "Lit_Solaris",
    "Lit_BrokenApril",
    "Arg_PISACowsMilk",
    "Arg_PISARapaNui",
    "PopSci_Caveman",
    "Enc_WikiMoon",
    "Lit_NorthWind",
]
QUESTION_NUMBERS = {
    "experiment": 6,
    "practice": 2,
    "test_practice": 1,
    "test_experiment": 2,
}


@dataclass
class Rating:
    id: int
    name: str
    text: str
    image_path: Path


@dataclass
class Instruction:
    id: int
    name: str
    text: str
    image_path: Path


@dataclass
class StimulusPage:
    number: int
    text: str
    image_path: Path
    aoi_image_path: Path


@dataclass
class ComprehensionQuestion:
    """A comprehension question belonging to a stimulus."""

    name: str
    id: str
    snippet_no: int
    question: str
    target: str
    distractor_a: str
    distractor_b: str
    distractor_c: str
    image_path: Path
    aoi_image_path: Path
    condition_no: int | str | None = None
    question_type: str | None = None


def _text_stimulus_from_aois(aois_df: pl.DataFrame) -> TextStimulus:
    """Build a pymovements text stimulus from an AOI table."""
    return TextStimulus(
        aois_df,
        aoi_column=settings.CHAR_IDX_COL,
        start_x_column="top_left_x",
        start_y_column="top_left_y",
        width_column="width",
        height_column="height",
        page_column=settings.PAGE_COL,
        trial_column=settings.TRIAL_COL,
        word_column="unit_of_analysis",
    )


@dataclass
class Stimulus:
    id: int
    name: str
    type: Literal["experiment", "practice", "test_practice", "test_experiment"]
    pages: list[StimulusPage]
    text_stimulus: pm.stimulus.TextStimulus
    questions: list[ComprehensionQuestion]
    instructions: list[Instruction]
    ratings: list[Rating]
    trial_id: str
    full_identifier: str = field(default="")
    correction_text_stimulus: pm.stimulus.TextStimulus | None = None

    def __post_init__(self):
        if not self.full_identifier:
            self.full_identifier = f"{self.name}_{self.id}"

    @classmethod
    def load(
        cls,
        stimulus_dir: Path,
        lang: str,
        country: str,
        labnum: int,
        stimulus_name: str,
        question_version: int,
        trial: str,
        enlarge_aois: bool = True,
        script_direction: str = "ltr",
    ) -> "Stimulus":
        # assert stimulus_name in NAMES, f"{stimulus_name!r} is not a valid stimulus name"
        stimulus_df_path = _ci_resolve(
            stimulus_dir / f"multipleye_stimuli_experiment_{lang}.xlsx"
        )
        assert stimulus_df_path.exists(), f"File {stimulus_df_path} does not exist"

        stimulus_df = pl.read_excel(stimulus_df_path, engine="calamine")
        stimulus_row = stimulus_df.row(
            by_predicate=pl.col("stimulus_name") == stimulus_name, named=True
        )

        lang = lang.lower()
        country = country.lower()

        stimulus_id = int(stimulus_row["stimulus_id"])
        stimulus_type = stimulus_row["stimulus_type"]
        assert stimulus_type in [
            "experiment",
            "practice",
            "test_practice",
            "test_experiment",
        ], f"{stimulus_type!r} is not a valid stimulus type"

        pages = []
        for column, value in stimulus_row.items():
            if column.startswith("page_") and value is not None:
                page_number = int(column.split("_")[1])
                image_path = (
                    stimulus_dir
                    / f"stimuli_images_{lang}_{country}_{labnum}"
                    / f"{stimulus_name.lower()}_id{int(stimulus_id)}_page_{page_number}_{lang}.png"
                )

                aoi_image_path = (
                    stimulus_dir
                    / f"aoi_stimuli_images_{lang}_{country}_{labnum}"
                    / f"{stimulus_name.lower()}_id{int(stimulus_id)}_page_{page_number}_{lang}_aoi.png"
                )

                page = StimulusPage(
                    number=page_number,
                    text=value,
                    image_path=image_path,
                    aoi_image_path=aoi_image_path,
                )
                assert page.image_path.exists(), (
                    f"File {page.image_path} does not exist"
                )
                pages.append(page)

        aoi_path = (
            stimulus_dir
            / f"aoi_stimuli_{lang}_{country}_{labnum}"
            / f"{stimulus_name.lower()}_{int(stimulus_id)}_aoi.csv"
        )

        aois_df = pl.read_csv(aoi_path)
        if enlarge_aois:
            aois_df = _enlarge_aois(aois_df, script_direction=script_direction)

        text_stimulus = _text_stimulus_from_aois(aois_df)

        # Fixation correction uses a UoA-independent AOI table when custom UoAs
        # are applied. The default-fixed copy is stored in provenance.
        correction_text_stimulus = None
        default_aoi_path = stimulus_dir / "provenance" / "aoi_default" / aoi_path.name
        if default_aoi_path.exists():
            default_aois_df = pl.read_csv(default_aoi_path)
            if enlarge_aois:
                default_aois_df = _enlarge_aois(
                    default_aois_df, script_direction=script_direction
                )
            correction_text_stimulus = _text_stimulus_from_aois(default_aois_df)

        questions_df_path = (
            stimulus_dir / f"multipleye_comprehension_questions_{lang}.xlsx"
        )
        questions_df = pl.read_excel(questions_df_path, engine="calamine")
        question_rows = questions_df.filter(
            pl.col("stimulus_name") == stimulus_name
        ).rows(named=True)
        questions = []
        for question_row in question_rows:
            question_name = question_row["item_id"]
            question_id = question_row["item_id"].split("_")[-1]
            snippet_no = question_row["snippet_no"]
            question = question_row["question"]
            target = question_row["target"]
            distractor_a = question_row["distractor_a"]
            distractor_b = question_row["distractor_b"]
            distractor_c = question_row["distractor_c"]
            question_image_path = (
                stimulus_dir
                / f"question_images_{lang}_{country}_{labnum}"
                / f"question_images_version_{question_version}"
                / f"{stimulus_name}_id{int(stimulus_id)}_question_{question_id}_{lang}.png"
            )

            aoi_qeustion_img_path = (
                stimulus_dir
                / f"aoi_question_images_{lang}_{country}_{labnum}"
                / f"question_images_version_{question_version}"
                / f"{stimulus_name}_id{int(stimulus_id)}_question_{question_id}_{lang}_aoi.png"
            )

            question = ComprehensionQuestion(
                name=question_name,
                id=question_id,
                snippet_no=snippet_no,
                question=question,
                target=target,
                distractor_a=distractor_a,
                distractor_b=distractor_b,
                distractor_c=distractor_c,
                image_path=question_image_path,
                aoi_image_path=aoi_qeustion_img_path,
                condition_no=question_row.get("condition_no"),
                question_type=question_row.get("question_type"),
            )
            questions.append(question)

        # TODO: Instructions are the same for all stimuli, so this is not the best place to put them
        instruction_df_path = (
            stimulus_dir
            / f"multipleye_participant_instructions_{lang}_with_img_paths.csv"
        )
        instruction_df = pl.read_csv(instruction_df_path)
        # rating_df = instruction_df.filter(pl.col("instruction_screen_id").is_in([15.0, 16.0, 17.0]))
        instructions = []
        ratings = []
        for instruction_row in instruction_df.iter_rows(named=True):
            instruction_id = instruction_row["instruction_screen_id"]
            if instruction_id in [15.0, 16.0, 17.0]:
                class_name = Rating
                list_name = ratings
            else:
                class_name = Instruction
                list_name = instructions
            instruction_name = instruction_row["instruction_screen_name"]
            instruction_text = instruction_row["instruction_screen_text"]
            instruction_image_path = (
                stimulus_dir
                / f"participant_instructions_images_{lang}_{country}_{labnum}"
                / instruction_row["instruction_screen_img_name"]
            )
            instruction_image_path = (
                stimulus_dir
                / f"participant_instructions_images_{lang}_{country}_{labnum}/{instruction_row['instruction_screen_img_name']}"
            )

            instruction = class_name(
                id=instruction_id,
                name=instruction_name,
                text=instruction_text,
                image_path=Path(instruction_image_path),
            )

            assert instruction.image_path.exists(), (
                f"File {instruction.image_path} does not exist."
            )
            list_name.append(instruction)

        if stimulus_type == "experiment":
            assert len(questions) == settings.NUM_QUESTIONS_EXPERIMENT, (
                f"{stimulus_id} has {len(questions)} questions instead of {settings.NUM_QUESTIONS_EXPERIMENT}"
            )
        elif stimulus_type == "practice":
            assert len(questions) == settings.NUM_QUESTIONS_PRACTICE, (
                f"{stimulus_id} has {len(questions)} questions instead of {settings.NUM_QUESTIONS_PRACTICE}"
            )

        stim = cls(
            id=stimulus_id,
            name=stimulus_name,
            full_identifier=stimulus_name + f"_{stimulus_id}",
            type=stimulus_type,
            pages=pages,
            text_stimulus=text_stimulus,
            questions=questions,
            instructions=instructions,
            ratings=ratings,
            trial_id=trial,
            correction_text_stimulus=correction_text_stimulus,
        )
        return stim


def _metadata_sampling_frequency(metadata_form: dict) -> object:
    """Read ``Default_frequency`` from a nested or top-level metadata form key.

    Real forms store it under
    ``Apparatus_lab_equipment.Sampling_rate.Default_frequency``. Older forms
    store it as a flat ``Default_frequency`` key, which remains supported.
    """
    apparatus = metadata_form.get("Apparatus_lab_equipment")
    if isinstance(apparatus, dict):
        sampling_rate = apparatus.get("Sampling_rate")
        if isinstance(sampling_rate, dict):
            value = sampling_rate.get("Default_frequency")
            if value is not None:
                return value
    return metadata_form.get("Default_frequency")


def _metadata_script_direction(metadata_form: dict | None) -> str | None:
    """Read ``Script_direction`` from a lab configuration or metadata form."""
    if not isinstance(metadata_form, dict):
        return None
    for key in ("Script_direction", "Script direction", "SCRIPT_DIRECTION"):
        value = metadata_form.get(key)
        if value is not None and str(value).strip():
            return str(value)

    tested_language = metadata_form.get("Tested_language")
    if isinstance(tested_language, dict):
        for key in ("Script_direction", "Script direction"):
            value = tested_language.get(key)
            if value is not None and str(value).strip():
                return str(value)
    return None


def _final_fix_dot_geometry(config: object) -> tuple[float, float, float] | None:
    """Derive the bottom fixation dot from the stimulus config.

    Newer stimulus configs write ``POS_BOTTOM_DOT_X_PX``,
    ``POS_BOTTOM_DOT_Y_PX`` and ``FIX_DOT_RADIUS`` directly. Older configs only
    contain the margins and the top fixation dot. For those, the bottom dot is
    derived with the same geometry as the image generator.
    """
    try:
        image_width = float(config.IMAGE_WIDTH_PX)
        image_height = float(config.IMAGE_HEIGHT_PX)
        min_left = float(config.MIN_MARGIN_LEFT_PX)
        min_right = float(config.MIN_MARGIN_RIGHT_PX)
        top_dot_x = float(config.FIX_DOT_X)
        resolution_y = float(config.RESOLUTION[1])
        screen_height_cm = float(config.SCREEN_SIZE_CM[1])
    except (AttributeError, IndexError, TypeError, ValueError, ZeroDivisionError):
        return None

    explicit_x = getattr(config, "POS_BOTTOM_DOT_X_PX", None)
    explicit_y = getattr(config, "POS_BOTTOM_DOT_Y_PX", None)
    explicit_radius = getattr(config, "FIX_DOT_RADIUS", None)
    if explicit_radius is None:
        explicit_radius = getattr(config, "FIX_DOT_RADIUS_PX", None)

    is_ltr = top_dot_x < image_width / 2
    dot_x = (
        float(explicit_x)
        if explicit_x is not None
        else image_width - min_right
        if is_ltr
        else min_left
    )
    dot_y = (
        float(explicit_y)
        if explicit_y is not None
        else int(image_height - 2 * resolution_y / screen_height_cm)
    )
    radius = (
        float(explicit_radius)
        if explicit_radius is not None
        else float(max(int(0.1 * min_left), 7))
    )
    return dot_x, dot_y, radius


@dataclass
class LabConfig:
    screen_resolution: tuple[int, int]
    screen_size_cm: tuple[float, float]
    screen_distance_cm: float
    image_resolution: tuple[int, int]
    image_size_cm: tuple[float, float]
    name_eye_tracker: str
    sampling_frequency_hz: float = None
    psychometric_tests: list[str] = None
    final_fix_dot_x: float | None = None
    final_fix_dot_y: float | None = None
    final_fix_dot_radius: float | None = None
    script_direction: str = "ltr"

    @classmethod
    def load(
        cls,
        stimulus_dir: Path,
        lang: str,
        country: str,
        labnum: int,
        city: str,
        year: int,
    ) -> "LabConfig":
        config_path = glob(
            f"config_{lang.lower()}_{country.lower()}_*_{labnum}_*.py",
            root_dir=stimulus_dir / "config",
        )
        assert len(config_path) == 1, (
            f"Found {len(config_path)} stimulus config files: {config_path}. Please check that the stimulus folder exists."
        )
        config_path = stimulus_dir / "config" / config_path[0]

        config_spec = importlib.util.spec_from_file_location(
            "stimulus_config", config_path
        )
        config = importlib.util.module_from_spec(config_spec)
        config_spec.loader.exec_module(config)

        json_config_path = (
            stimulus_dir
            / "config"
            / f"MultiplEYE_{lang}_{country}_{city}_{labnum}_{year}_lab_configuration.json"
        )

        final_metadata_path = find_metadata_form(
            stimulus_dir.parent / "documentation",
            None,
            language=lang,
            country=country,
            city=city,
            lab_number=labnum,
            year=year,
        )

        with open(json_config_path) as f:
            json_config = json.load(f)

        logger.info(f"Lab config loaded from {config_path}")
        logger.info(f"JSON lab config loaded from {json_config_path}")

        # if the final data has been collected and this is not just a sanity check
        sampling_frequency_hz = None
        final_metadata_json = None
        if final_metadata_path is not None:
            final_metadata_json = load_metadata_form(final_metadata_path)
            sampling_frequency_hz = _metadata_sampling_frequency(final_metadata_json)
        if sampling_frequency_hz is None:
            sampling_frequency_hz = settings.EXPECTED_SAMPLING_RATE_HZ

        script_direction = _metadata_script_direction(json_config)
        if script_direction is None and final_metadata_json is not None:
            script_direction = _metadata_script_direction(final_metadata_json)
        script_direction = normalize_script_direction(script_direction)

        psychometric_tests = json_config.get("Psychometric_tests", {})
        if not isinstance(psychometric_tests, dict):
            raise TypeError(
                f"'Psychometric_tests' in lab configuration JSON must be an object (dict), "
                f"got {type(psychometric_tests).__name__}. "
                f"Check file: {json_config_path}"
            )
        tests = [k for k in psychometric_tests if k != "Are_tests_conducted"]
        fix_dot = _final_fix_dot_geometry(config)

        return cls(
            screen_resolution=config.RESOLUTION,
            screen_size_cm=config.SCREEN_SIZE_CM,
            screen_distance_cm=config.DISTANCE_CM,
            image_resolution=(config.IMAGE_WIDTH_PX, config.IMAGE_HEIGHT_PX),
            image_size_cm=config.IMAGE_SIZE_CM,
            name_eye_tracker=json_config["Name_eye-tracker"],
            sampling_frequency_hz=sampling_frequency_hz,
            psychometric_tests=tests if tests else None,
            final_fix_dot_x=fix_dot[0] if fix_dot else None,
            final_fix_dot_y=fix_dot[1] if fix_dot else None,
            final_fix_dot_radius=fix_dot[2] if fix_dot else None,
            script_direction=script_direction,
        )

    @classmethod
    def load_generic(cls, config_path: Path) -> "LabConfig":
        """Load the lab configuration for a generic (non-MultiplEYE) dataset.

        Parameters
        ----------
        config_path : Path
            Path to the dataset's ``lab_config.yaml``.

        Returns
        -------
        LabConfig
            A LabConfig object. ``final_fix_dot_*`` stays unset because the
            fixation-trigger-dot geometry is MultiplEYE specific.

        Raises
        ------
        ValueError
            If required fields are missing.
        """
        with open(config_path, encoding="utf8") as f:
            data = yaml.safe_load(f) or {}

        required = (
            "name_eye_tracker",
            "sampling_frequency_hz",
            "screen_resolution_px",
            "screen_size_cm",
            "screen_distance_cm",
        )
        missing = [key for key in required if data.get(key) is None]
        if missing:
            raise ValueError(
                f"Lab config '{config_path}' is missing required field(s): "
                f"{', '.join(missing)}."
            )

        screen_resolution = tuple(data["screen_resolution_px"])
        screen_size_cm = tuple(data["screen_size_cm"])
        image_resolution = tuple(data.get("image_resolution_px") or screen_resolution)
        image_size_cm = tuple(data.get("image_size_cm") or screen_size_cm)

        logger.info(f"Lab config loaded from {config_path}")
        return cls(
            screen_resolution=screen_resolution,
            screen_size_cm=screen_size_cm,
            screen_distance_cm=data["screen_distance_cm"],
            image_resolution=image_resolution,
            image_size_cm=image_size_cm,
            name_eye_tracker=data["name_eye_tracker"],
            sampling_frequency_hz=data["sampling_frequency_hz"],
            psychometric_tests=data.get("psychometric_tests") or None,
        )


def load_stimuli(
    stimulus_dir: Path,
    lang: str,
    country: str,
    labnum: int,
    city: str,
    year: int,
    question_version: int,
) -> tuple[list[Stimulus], LabConfig]:
    stimuli = []
    for stimulus_name in NAMES:
        stimulus = Stimulus.load(
            stimulus_dir, lang, country, labnum, stimulus_name, question_version
        )
        stimuli.append(stimulus)
    config = LabConfig.load(stimulus_dir, lang, country, labnum, city, year)

    return stimuli, config
