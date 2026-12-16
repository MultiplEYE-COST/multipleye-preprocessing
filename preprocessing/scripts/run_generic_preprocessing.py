"""Generic preprocessing runner for non-MultiplEYE datasets.

The first supported dataset is PoTeC. The runner only uses the normalized
session, stimulus, AOI and gaze interfaces supplied by
:class:`GenericDataCollection`.
"""

from __future__ import annotations

import polars as pl
from tqdm import tqdm

import preprocessing
from preprocessing import settings
from preprocessing.data_collection.generic_data_collection import (
    GenericDataCollection,
)
from preprocessing.data_collection.generic_outputs import write_generic_outputs
from preprocessing.data_collection.potec_data_collection import PoTeCDataCollection
from preprocessing.metrics.data_loss import compute_data_loss
from preprocessing.utils.column_nesting import unnest_if_nested
from preprocessing.utils.logging import get_logger

__all__ = ["run_generic_preprocessing"]

FIXATION_FILE_COLUMNS = ["onset", "duration", "location_x", "location_y", "page"]


def _collection_class(experiment_type: str | None) -> type[GenericDataCollection]:
    normalized = str(experiment_type or "").strip().lower()
    registry: dict[str, type[GenericDataCollection]] = {
        "potec": PoTeCDataCollection,
    }
    if normalized not in registry:
        supported = ", ".join(sorted(registry))
        raise ValueError(
            f"Unsupported generic experiment type: {experiment_type!r}. "
            f"Supported generic types: [{supported}]."
        )
    return registry[normalized]


def _weighted_data_loss_ratio(
    per_trial: pl.DataFrame | None,
    samples: pl.DataFrame,
) -> float | None:
    """Return a sample-weighted session loss ratio over per-trial ratios.

    Generic recordings can be split into multiple files per session with gaps
    between their timestamps. The session ratio must therefore not be derived
    from the global time span of all samples; that would count gaps between
    files as data loss. Weight each trial ratio by its sample count instead.
    """
    if not isinstance(per_trial, pl.DataFrame) or per_trial.is_empty():
        return None
    required = {"trial", "stimulus", "data_loss_ratio"}
    if not required.issubset(per_trial.columns):
        return None

    counts = (
        samples.group_by(["trial", "stimulus"])
        .len()
        .with_columns(
            pl.col("trial").cast(pl.Utf8),
            pl.col("stimulus").cast(pl.Utf8),
        )
    )
    trial_loss = per_trial.select(
        "trial",
        "stimulus",
        "data_loss_ratio",
    ).with_columns(
        pl.col("trial").cast(pl.Utf8),
        pl.col("stimulus").cast(pl.Utf8),
    )
    merged = trial_loss.join(counts, on=["trial", "stimulus"], how="inner")
    total_samples = merged.select(pl.col("len").sum()).item()
    if not total_samples:
        return None
    weighted = merged.select(
        (pl.col("data_loss_ratio") * pl.col("len")).sum() / pl.col("len").sum()
    ).item()
    if weighted is None:
        return None
    return round(float(weighted), 3)


def _fixation_correction_enabled(lab_config: object) -> bool:
    """Return whether correction is enabled and has dot geometry available."""
    if not settings.RUN_FIXATION_CORRECTION:
        return False
    dot_values = (
        getattr(lab_config, "final_fix_dot_x", None),
        getattr(lab_config, "final_fix_dot_y", None),
        getattr(lab_config, "final_fix_dot_radius", None),
    )
    if any(value is None for value in dot_values):
        get_logger().warning(
            "Fixation correction is enabled but the lab config has no final "
            "fixation dot geometry. Skipping correction for this dataset."
        )
        return False
    return True


def _process_session(
    data_collection: GenericDataCollection,
    session,
    logger,
) -> None:
    """Run the shared generic stages for one session."""
    gaze = data_collection.load_session_gaze(session)

    sampling_rate = gaze.experiment.sampling_rate or float(
        getattr(gaze, "_metadata", {}).get("sampling_rate", 1000.0)
    )
    (
        gaze._measure_total_data_loss_ratio,
        gaze._per_page_data_loss,
        gaze._per_trial_data_loss,
    ) = compute_data_loss(
        gaze.samples,
        sampling_rate=sampling_rate,
        pixel_column=settings.DATA_LOSS_MISSINGNESS_COLUMN,
        page_columns=list(gaze.trial_columns),
        trial_columns=["trial", "stimulus"],
    )
    weighted_loss = _weighted_data_loss_ratio(
        gaze._per_trial_data_loss,
        gaze.samples,
    )
    if weighted_loss is not None:
        gaze._measure_total_data_loss_ratio = weighted_loss

    logger.info("Saving session metadata for %s", session.sid)
    preprocessing.save_session_metadata(session.sid, gaze)

    preprocessing.preprocess_gaze(gaze)
    preprocessing.save_raw_data(session.sid, gaze)

    session.pm_gaze_metadata = gaze._metadata
    session.set_gaze_tables(gaze)
    session._measure_total_data_loss_ratio = getattr(
        gaze,
        "_measure_total_data_loss_ratio",
        None,
    )
    session._measure_blink_loss_ratio = getattr(
        gaze,
        "_measure_blink_loss_ratio",
        None,
    )
    session._per_page_data_loss = getattr(gaze, "_per_page_data_loss", None)
    session._per_page_blink_loss = getattr(gaze, "_per_page_blink_loss", None)
    session._per_trial_data_loss = getattr(gaze, "_per_trial_data_loss", None)
    session._per_trial_blink_loss = getattr(gaze, "_per_trial_blink_loss", None)

    if settings.RUN_FIXATION_DETECTION:
        preprocessing.detect_fixations(gaze)
        if gaze.events is not None:
            unnest_if_nested(gaze.events, gaze.events.frame, ["location"])

        correction_columns: list[str] = []
        if _fixation_correction_enabled(session.lab_config):
            preprocessing.correct_fixations(gaze, session.stimuli, session.lab_config)
            correction_columns = [
                "location_x_original",
                "location_y_original",
                "correction_algorithm",
            ]

        preprocessing.save_events_data(
            settings.FIXATION,
            session.sid,
            "trial",
            ["trial", "stimulus"],
            FIXATION_FILE_COLUMNS + correction_columns,
            gaze,
        )
        session.fixations = True
    else:
        session.fixations = False

    if settings.RUN_SACCADE_DETECTION:
        preprocessing.detect_saccades(gaze)
        preprocessing.save_events_data(
            settings.SACCADE,
            session.sid,
            "trial",
            ["trial", "stimulus"],
            [
                "onset",
                "duration",
                "amplitude",
                "peak_velocity",
                "dispersion",
                "page",
            ],
            gaze,
        )
        if gaze.events is not None:
            unnest_if_nested(gaze.events, gaze.events.frame, ["location"])
        session.saccades = True
    else:
        session.saccades = False

    if (
        gaze.events is None
        or gaze.events.frame.filter(pl.col("name") == settings.FIXATION).is_empty()
    ):
        logger.warning(
            "Fixations missing for %s. Skipping AOI mapping and scanpaths.",
            session.sid,
        )
    else:
        preprocessing.map_fixations_to_aois(gaze, session.stimuli)
        preprocessing.save_scanpaths(session.sid, gaze)
        preprocessing.save_session_metadata(session.sid, gaze)

    session.reading_measures = False
    if settings.RUN_READING_MEASURES:
        if gaze.events is None or settings.WORD_IDX_COL not in gaze.events.columns:
            logger.warning(
                "Mapped events have no %s column for %s. Skipping reading measures.",
                settings.WORD_IDX_COL,
                session.sid,
            )
        else:
            reading_measures = preprocessing.calculate_reading_measures(
                gaze,
                session.stimuli,
            )
            preprocessing.save_reading_measures(session.sid, reading_measures)
            session.reading_measures = True


def run_generic_preprocessing(
    data_collection: GenericDataCollection | None = None,
) -> GenericDataCollection:
    """Run the generic preprocessing stages for all sessions.

    Parameters
    ----------
    data_collection : GenericDataCollection, optional
        Already initialized collection. When omitted, the collection class is
        selected from ``settings.EXPERIMENT_TYPE`` and created from
        ``settings.DATASET_DIR``.

    Returns
    -------
    GenericDataCollection
        The processed collection.
    """
    logger = get_logger()
    if data_collection is None:
        collection_cls = _collection_class(settings.EXPERIMENT_TYPE)
        data_collection = collection_cls.create_from_data_folder(
            settings.DATASET_DIR,
            output_dir=settings.OUTPUT_DIR,
            data_collection_name=settings.DATA_COLLECTION_NAME,
        )

    for session in (pbar := tqdm(data_collection)):
        pbar.set_description(f"Preprocessing session {session.sid}:")
        _process_session(data_collection, session, logger)

    write_generic_outputs(data_collection)
    return data_collection
