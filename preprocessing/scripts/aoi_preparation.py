"""Prepare and validate AOI files in the prepared stimulus folder."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import polars as pl

from ..mapping.aoi import prepare_aoi_file
from ..models.dcn import Dcn
from ..utils.logging import get_logger

logger = get_logger()

AOI_MANIFEST_NAME = ".aoi_manifest.json"
AOI_PIPELINE_VERSION = 2
AOI_REQUIRED_COLUMNS = (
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
)


def prepare_aoi_folder(
    source_stimulus_path: Path,
    preprocessed_stimulus_path: Path,
    dcn: Dcn,
) -> None:
    """Prepare, validate and record the AOI files for one stimulus version."""
    from preprocessing import settings

    aoi_folder = f"aoi_stimuli_{dcn.lang.lower()}_{dcn.country.lower()}_{dcn.lab}"
    source_aoi_path = source_stimulus_path / aoi_folder
    destination_aoi_path = preprocessed_stimulus_path / aoi_folder
    if not source_aoi_path.exists():
        logger.warning(f"Source AOI path {source_aoi_path} does not exist.")
        return

    custom_uoas = bool(settings.CUSTOM_UOAS)
    uoa_source = (
        source_stimulus_path / "custom_units_of_analysis" if custom_uoas else None
    )
    if custom_uoas and not uoa_source.exists():
        raise FileNotFoundError(
            "Custom UoAs are enabled but no custom_units_of_analysis folder was "
            f"found for '{source_stimulus_path}'. Add the folder or disable custom UoAs."
        )

    fingerprint = _build_fingerprint(source_aoi_path, uoa_source)
    manifest_path = destination_aoi_path / AOI_MANIFEST_NAME
    if not settings.RECALCULATE and _manifest_matches(
        manifest_path, fingerprint, destination_aoi_path
    ):
        logger.debug(f"AOI files are current in {destination_aoi_path}. Skipping.")
        return

    logger.info(f"Preparing AOI files in {destination_aoi_path}...")
    provenance = preprocessed_stimulus_path / "provenance"
    temp_path = destination_aoi_path.with_name(destination_aoi_path.name + ".tmp")
    default_temp = provenance / "aoi_default.tmp"
    units_temp = provenance / "units_of_analysis.tmp"
    for path in (temp_path, default_temp, units_temp):
        if path.exists():
            shutil.rmtree(path)
    temp_path.mkdir(parents=True)
    if custom_uoas:
        default_temp.mkdir(parents=True)

    try:
        for source_file in sorted(source_aoi_path.glob("[!.]*.csv")):
            shutil.copy2(source_file, temp_path / source_file.name)
        _split_aoi_files(temp_path)

        missing_text_uoa: list[str] = []
        missing_question_uoa: list[str] = []
        for aoi_file in sorted(temp_path.glob("[!.]*.csv")):
            custom_uoa_file = uoa_source / aoi_file.name if uoa_source else None
            if custom_uoa_file is not None and not custom_uoa_file.exists():
                if "_questions" in aoi_file.stem:
                    missing_question_uoa.append(aoi_file.name)
                else:
                    missing_text_uoa.append(aoi_file.name)
                custom_uoa_file = None
            prepare_aoi_file(
                aoi_file,
                custom_uoa_file=custom_uoa_file,
                uoa_column_name=settings.UOA_COLUMN,
                uoa_idx_column_name=settings.UOA_IDX_COLUMN,
                default_copy_path=(
                    default_temp / aoi_file.name if custom_uoas else None
                ),
            )

        if missing_text_uoa:
            raise FileNotFoundError(
                "Custom UoAs are enabled but no matching UoA file was found for "
                "text AOIs: " + ", ".join(sorted(missing_text_uoa))
            )
        if missing_question_uoa:
            logger.warning(
                "No custom UoA files were found for question AOIs. Using default "
                "units for: " + ", ".join(sorted(missing_question_uoa))
            )

        if not _outputs_valid(temp_path, fingerprint["outputs"]):
            raise ValueError(
                f"AOI preparation produced invalid output in '{temp_path}'."
            )
        _write_applied_units(temp_path, units_temp)
        _swap_folder(units_temp, provenance / "units_of_analysis")
        _copy_custom_uoa_inputs(uoa_source, provenance, custom_uoas)
        if custom_uoas:
            if not _outputs_valid(default_temp, fingerprint["outputs"]):
                raise ValueError(
                    f"AOI preparation produced invalid output in '{default_temp}'."
                )
            _swap_folder(default_temp, provenance / "aoi_default")
        else:
            stale_default = provenance / "aoi_default"
            if stale_default.exists():
                shutil.rmtree(stale_default)
        stale_sources = provenance / "aoi_sources"
        if stale_sources.exists():
            shutil.rmtree(stale_sources)

        (temp_path / AOI_MANIFEST_NAME).write_text(
            json.dumps(fingerprint, indent=2), encoding="utf-8"
        )
        _swap_folder(temp_path, destination_aoi_path)
        logger.info(f"AOI files prepared in {destination_aoi_path}.")
    except Exception:
        for path in (temp_path, default_temp, units_temp):
            if path.exists():
                shutil.rmtree(path)
        raise


def _build_fingerprint(
    source_aoi_path: Path,
    uoa_source: Path | None,
) -> dict:
    """Build the manifest that describes the AOI preparation inputs."""
    from preprocessing import settings

    custom_uoas = bool(settings.CUSTOM_UOAS)
    return {
        "aoi_pipeline_version": AOI_PIPELINE_VERSION,
        "custom_uoas": custom_uoas,
        "uoa_column": settings.UOA_COLUMN,
        "uoa_idx_column": settings.UOA_IDX_COLUMN,
        "uoa_level": settings.UOA_LEVEL,
        "uoa_source": "custom" if custom_uoas else "space_delimited",
        "source_aoi_sha256": _hash_folder(source_aoi_path),
        "custom_uoa_sha256": _hash_folder(uoa_source) if custom_uoas else None,
        "outputs": _expected_outputs(source_aoi_path),
    }


def _manifest_matches(
    manifest_path: Path,
    expected: dict,
    destination_aoi_path: Path,
) -> bool:
    """Return True when the stored manifest and the prepared outputs are current."""
    if not manifest_path.exists():
        return False
    try:
        stored = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if stored != expected:
        return False
    if not _outputs_valid(destination_aoi_path, expected["outputs"]):
        return False

    provenance = destination_aoi_path.parent / "provenance"
    if not (provenance / "units_of_analysis").exists():
        return False
    if expected["custom_uoas"]:
        return (provenance / "aoi_default").exists()
    return True


def _hash_folder(directory: Path | None) -> str | None:
    """Return a content hash for the CSV files in *directory*."""
    if directory is None or not directory.exists():
        return None
    entries = []
    for file in sorted(directory.glob("*.csv")):
        entries.append(f"{file.name}:{hashlib.sha256(file.read_bytes()).hexdigest()}")
    return hashlib.sha256("\n".join(entries).encode()).hexdigest()


def _expected_outputs(source_aoi_path: Path) -> list[str]:
    """Return the expected prepared AOI file names."""
    source_files = sorted(source_aoi_path.glob("[!.]*.csv"))
    if len(source_files) == 24:
        return [file.name for file in source_files]
    if len(source_files) != 12:
        raise ValueError(
            f"Unexpected number of source AOI files ({len(source_files)}) in "
            f"'{source_aoi_path}'. Expected 12 (not split) or 24 (already split)."
        )
    outputs = []
    for file in source_files:
        outputs.append(file.name)
        outputs.append(f"{file.stem}_questions{file.suffix}")
    return sorted(outputs)


def _split_aoi_files(directory: Path) -> None:
    """Split combined AOI files into text and question files in *directory*."""
    aoi_files = sorted(directory.glob("[!.]*.csv"))
    if len(aoi_files) == 24:
        return
    if len(aoi_files) != 12:
        raise ValueError(
            f"Unexpected number of AOI files ({len(aoi_files)}) in '{directory}'. "
            "Expected 12 (not split) or 24 (already split)."
        )

    logger.info("Splitting AOI files into text and question AOIs...")
    for aoi_file in aoi_files:
        df = pl.read_csv(aoi_file)
        is_question = pl.col("page").str.contains("question")
        texts = df.filter(~is_question)
        questions = df.filter(is_question)
        if "question_image_version" in texts.columns:
            texts = texts.drop("question_image_version")
        texts.write_csv(aoi_file)
        questions.write_csv(directory / f"{aoi_file.stem}_questions{aoi_file.suffix}")


def _outputs_valid(directory: Path, expected: list[str]) -> bool:
    """Return True when all expected AOI files exist with the required columns."""
    for name in expected:
        path = directory / name
        if not path.exists():
            return False
        try:
            columns = set(pl.read_csv(path, n_rows=0).columns)
        except Exception:
            return False
        if not set(AOI_REQUIRED_COLUMNS).issubset(columns):
            return False
    return True


def _swap_folder(temp_path: Path, destination_path: Path) -> None:
    """Replace *destination_path* with *temp_path* without a partial folder."""
    backup = destination_path.with_name(destination_path.name + ".old")
    if backup.exists():
        shutil.rmtree(backup)
    if destination_path.exists():
        destination_path.rename(backup)
    temp_path.rename(destination_path)
    if backup.exists():
        shutil.rmtree(backup)


def _copy_custom_uoa_inputs(
    uoa_source: Path | None,
    provenance: Path,
    custom_uoas: bool,
) -> None:
    """Copy the custom UoA inputs into the output provenance folder."""
    provenance.mkdir(parents=True, exist_ok=True)
    destination = provenance / "custom_units_of_analysis"
    if destination.exists():
        shutil.rmtree(destination)
    if custom_uoas and uoa_source is not None:
        shutil.copytree(uoa_source, destination)


def _write_applied_units(aoi_dir: Path, destination: Path) -> None:
    """Write the applied units as CSV files shaped like custom UoA inputs."""
    destination.mkdir(parents=True, exist_ok=True)
    for aoi_file in sorted(aoi_dir.glob("[!.]*.csv")):
        df = pl.read_csv(aoi_file)
        columns = [
            "page",
            "char",
            "char_idx",
            "unit_of_analysis",
            "unit_of_analysis_idx",
        ]
        if "question_image_version" in df.columns:
            columns.append("question_image_version")
        df.select(columns).write_csv(destination / aoi_file.name)
