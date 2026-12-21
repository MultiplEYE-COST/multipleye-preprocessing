"""Utility script to restructure psychometric tests data folders."""

import argparse
import filecmp
import shutil
from pathlib import Path

import yaml

from preprocessing import settings
from preprocessing.models.sid import Sid
from preprocessing.utils import get_logger, validate_psychometric_data

logger = get_logger()


def fix_psychometric_tests_structure(
    config_folder: Path | None = None,
    data_folder: Path | None = None,
    out_folder: Path | None = None,
):
    """Restructure psychometric tests data into per-participant folders.

    This function processes configuration files in ``config_folder`` and data
    directories within ``data_folder``. It identifies tests, organises each
    participant's test data based on the configuration, and relocates data to a
    per-participant directory format in ``out_folder``.

    The test data and config files are *moved* (not copied) into the session
    folders. After the restructuring succeeds, the now-empty task-first source
    folders are removed so the original structure does not remain as a duplicate.

    The function is idempotent: it can be rerun after a partial or complete
    restructure. Missing source folders are tolerated when ``out_folder`` already
    contains sessions, existing session folders are reused, and files that were
    already moved are not moved again.

    Parameters
    ----------
    config_folder : Path
        The folder containing configuration files (.yaml) for the psychometric tests.
        (default: config.PSYM_PARTICIPANT_CONFIGS)
    data_folder : Path
        The folder containing raw test data for participants.
        The data is assumed to be structured with subfolders for each test type.
        (default: config.PSYM_CORE_DATA)
    out_folder : Path
        Session folder where the restructured data / user folders will be saved.
        If not provided, defaults to the folder specified in the config.
        (default: config.PSYCHOMETRIC_TESTS_DIR)

    Notes
    -----
    1. The function identifies participants and their corresponding session data based on the file
       naming convention in the ``config_folder``.
    2. Configurations ending with specific session markers ('S1', 'S2')
       are transformed into specific folder names ('PT1', 'PT2') to create session directories.
    3. Any missing tests for a participant are logged to the console.
    4. Session data that has no matching participant config is still moved into a session-first
       folder (no config YAML is generated), and a warning lists every such session.
    5. Data in test roots that are not part of the psychometric test mapping (e.g. 'MoCA')
       is left in place in the source and logged as a warning. The source folder is only
       removed once it is fully empty.
    6. Conflicting files are never overwritten. Identical duplicates are removed; differing
       files are both kept and one is renamed with a ``.conflict`` suffix.

    Raises
    ------
    TypeError:
        If ``config_folder``, ``data_folder``, or ``out_folder`` are not of type ``Path``.
    FileNotFoundError:
        If a source folder is missing and ``out_folder`` contains no session folders.
    ValueError:
        If no configs or adoptable data are found and ``out_folder`` contains no
        session folders.
    """
    if config_folder is None:
        config_folder = settings.PSYM_PARTICIPANT_CONFIGS
    if data_folder is None:
        data_folder = settings.PSYM_CORE_DATA
    if out_folder is None:
        out_folder = settings.PSYCHOMETRIC_TESTS_DIR

    # Check that the folders are of type Path
    if not isinstance(config_folder, Path):
        raise TypeError("config_folder must be of type Path.")
    if not isinstance(data_folder, Path):
        raise TypeError("data_folder must be of type Path.")
    if not isinstance(out_folder, Path):
        raise TypeError("out_folder must be of type Path.")

    # A complete or partial restructure can remove the task-first sources. Only
    # require them when the output does not already contain sessions.
    has_sessions = _has_session_folders(out_folder)
    if not config_folder.exists() and not has_sessions:
        msg = f"config_folder does not exist: {config_folder}"
        # try to look for zip files in the parent directory
        # (psychometric-tests-sessions/ instead of psychometric-tests-sessions/core_data/...)
        zip_search_path = config_folder.parent.parent
        if zip_search_path.exists():
            zip_files = list(zip_search_path.glob("*.zip"))
            if zip_files:
                zip_names = [f.name for f in zip_files]
                msg += (
                    f"\nFound zip files in {zip_search_path}: {zip_names}. "
                    "Find out if these zips include the desired data and unzip them."
                )
        raise FileNotFoundError(msg)
    if not data_folder.exists() and not has_sessions:
        raise FileNotFoundError(f"data_folder does not exist: {data_folder}")

    # Create out folder if it does not exist
    out_folder.mkdir(parents=True, exist_ok=True)

    # Configs may already live in session folders after a partial restructure.
    configs = _discover_config_files(config_folder, out_folder)
    # Without any configs there is nothing to restructure unless there is
    # session data present that can be adopted regardless of a config.
    if not configs and not _has_adoptable_data(data_folder) and not has_sessions:
        raise ValueError(f"No configuration files ('*.yaml') found in {config_folder}.")

    for config_file in configs.values():
        with open(config_file) as f:
            try:
                yaml.safe_load(f)
            except yaml.YAMLError as exc:
                logger.error(f"Error reading configuration file {config_file}: {exc}")
                continue

        # Use Sid for robust matching of source data and session folders.
        config_sid = _try_sid(config_file.stem)
        session_folder = _resolve_session_folder(
            out_folder, config_file.stem, config_sid
        )

        _move_session_data(session_folder, data_folder, config_file.stem, config_sid)

        # Move the config into the session folder unless it is already there.
        _move_merge(config_file, session_folder / config_file.name)

    # Adopt any remaining session data that has no participant config.
    _adopt_orphan_data(data_folder, out_folder, set(configs))

    # Run validation after restructuring
    validate_psychometric_data(config_folder, out_folder, is_restructured=True)

    # Clean up the now-empty task-first source structure.
    _cleanup_source_after_restructure(config_folder, data_folder)


def _normalize_session_name(name: str) -> str:
    """Return the session-first folder name for *name*, normalizing S to PT.

    Non-SID-compliant names are returned unchanged so the source folder name is
    preserved verbatim.
    """
    try:
        config_sid = Sid(name)
        target_sid = Sid(
            pid=config_sid.pid,
            lang=config_sid.lang,
            country=config_sid.country,
            lab=config_sid.lab,
            session=config_sid.session.replace("S", "PT")
            if config_sid.session.startswith("S")
            else config_sid.session,
            postfix=config_sid.postfix,
        )
        return str(target_sid)
    except (ValueError, TypeError):
        return name


def _try_sid(name: str) -> Sid | None:
    """Return a :class:`Sid` for *name*, or ``None`` when it is not SID-compliant."""
    try:
        return Sid(name)
    except (ValueError, TypeError):
        return None


def _has_session_folders(out_folder: Path) -> bool:
    """Return True if *out_folder* contains at least one SID-named session folder."""
    if not out_folder.exists():
        return False
    return any(
        child.is_dir() and _try_sid(child.name) is not None
        for child in out_folder.iterdir()
    )


def _discover_config_files(config_folder: Path, out_folder: Path) -> dict[str, Path]:
    """Map normalized session names to their participant config file.

    Configs are discovered in the task-first source first and in the
    session-first output second, so a rerun finds configs that were already
    moved. The source config wins when both locations contain one.
    """
    configs: dict[str, Path] = {}
    for folder, patterns in (
        (config_folder, ("*.yaml",)),
        (out_folder, ("*.yaml", "*/*.yaml")),
    ):
        if not folder.exists():
            continue
        for pattern in patterns:
            for config_file in sorted(folder.glob(pattern)):
                configs.setdefault(
                    _normalize_session_name(config_file.stem), config_file
                )
    return configs


def _resolve_session_folder(
    out_folder: Path, name: str, config_sid: Sid | None
) -> Path:
    """Return the existing session folder for *name*, creating it when missing.

    Exact normalized names win. Otherwise, a SID-compliant folder that
    soft-matches the config SID is reused, so S1 and PT1 sessions do not create
    duplicate folders.
    """
    target_name = _normalize_session_name(name)
    exact = out_folder / target_name
    if exact.exists():
        return exact

    if config_sid is not None and out_folder.exists():
        for candidate in out_folder.iterdir():
            if not candidate.is_dir():
                continue
            candidate_sid = _try_sid(candidate.name)
            if candidate_sid is not None and config_sid.equals_soft(candidate_sid):
                return candidate

    exact.mkdir(parents=True, exist_ok=True)
    return exact


def _move_session_data(
    session_folder: Path, data_folder: Path, name: str, config_sid: Sid | None
) -> None:
    """Move all of a session's test data into its session-first folder."""
    for folder_name in settings.PSYCHOMETRIC_TEST_FOLDERS:
        # Try exact match first
        old_path = data_folder / folder_name / name

        # If not found and it's a valid SID, try soft matching
        if not old_path.exists() and config_sid:
            test_type_dir = data_folder / folder_name
            if test_type_dir.exists():
                for potential_dir in test_type_dir.iterdir():
                    if potential_dir.is_dir():
                        try:
                            folder_sid = Sid(potential_dir.name)
                            if config_sid.equals_soft(folder_sid):
                                old_path = potential_dir
                                break
                        except (ValueError, TypeError):
                            continue

        # We move the data if it actually exists
        if old_path.exists():
            new_test_path = session_folder / folder_name
            new_test_path.mkdir(parents=True, exist_ok=True)
            _move_merge(old_path, new_test_path)


def _adopt_orphan_data(
    data_folder: Path, out_folder: Path, configured: set[str]
) -> None:
    """Move session data that has no participant config into session-first folders.

    Collects the per-test subfolders still present in the task-first source after the
    config-driven restructure, groups them by soft-equal session SID, and moves each
    group into a session-first folder. No participant config YAML is generated; the
    session is processed later based on whatever data is available.

    *configured* holds the normalized names of sessions that already have a config.
    Data merging into those sessions does not produce a false missing-config
    warning. A single warning is emitted for the remaining sessions.
    """
    if not data_folder.exists():
        return

    # Normalized session name -> {test folder name: source path}
    orphans: dict[str, dict[str, Path]] = {}

    for test_name in settings.PSYCHOMETRIC_TEST_FOLDERS:
        test_root = data_folder / test_name
        if not test_root.is_dir():
            continue
        for potential_dir in test_root.iterdir():
            if not potential_dir.is_dir():
                continue
            target = _normalize_session_name(potential_dir.name)
            orphans.setdefault(target, {}).setdefault(test_name, potential_dir)

    if not orphans:
        return

    missing: list[str] = []
    for target_name, test_sources in sorted(orphans.items()):
        session_folder = _resolve_session_folder(
            out_folder, target_name, _try_sid(target_name)
        )
        for test_name, src in test_sources.items():
            _move_merge(src, session_folder / test_name)
        if target_name not in configured:
            missing.append(target_name)

    if missing:
        logger.warning(
            f"No participant config for {len(missing)} session(s); "
            f"restructured data anyway (no config generated): {sorted(missing)}"
        )


def _has_adoptable_data(data_folder: Path) -> bool:
    """Return True if any mapped test root still contains session data to adopt."""
    if not data_folder.exists():
        return False
    for test_name in settings.PSYCHOMETRIC_TEST_FOLDERS:
        test_root = data_folder / test_name
        if test_root.is_dir() and any(test_root.iterdir()):
            return True
    return False


def _move_merge(src: Path, dst: Path) -> None:
    """Move *src* to *dst*, merging directories without overwriting files.

    Identical files are deduplicated silently. When the same path already exists
    with different content, both files are kept: the incoming file is renamed
    with a ``.conflict`` suffix and a warning reports both paths.
    """
    if src.resolve() == dst.resolve():
        return
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        return
    if src.is_dir() and dst.is_dir():
        for item in src.iterdir():
            _move_merge(item, dst / item.name)
        src.rmdir()
        return
    if _files_equal(src, dst):
        src.unlink()
        return

    conflict = _conflict_path(dst)
    shutil.move(str(src), str(conflict))
    logger.warning(
        f"Conflicting files kept: '{dst}' and '{conflict}'. "
        "Both files were preserved; review them before continuing."
    )


def _files_equal(a: Path, b: Path) -> bool:
    """Return True if *a* and *b* are files with identical content."""
    return a.is_file() and b.is_file() and filecmp.cmp(a, b, shallow=False)


def _conflict_path(target: Path) -> Path:
    """Return a non-existing path next to *target* with a ``.conflict`` suffix."""
    suffixes = "".join(target.suffixes)
    stem = target.name[: -len(suffixes)] if suffixes else target.name
    candidate = target.parent / f"{stem}.conflict{suffixes}"
    counter = 1
    while candidate.exists():
        candidate = target.parent / f"{stem}.conflict{counter}{suffixes}"
        counter += 1
    return candidate


def _cleanup_source_after_restructure(config_folder: Path, data_folder: Path) -> None:
    """Remove the source task-first folders after a successful restructure.

    Participant configs and mapped test data are moved (not copied) during the restructure,
    so the original task-first folders only remain where data could not be moved (for example
    test roots that are not part of the psychometric test mapping, or non-SID-compliant
    folders). Empty folders are removed so the legacy source structure does not stay around
    as a duplicate; anything left over is logged as a warning.
    """
    removed: list[Path] = []

    if config_folder.exists():
        leftovers = list(config_folder.iterdir())
        if not leftovers:
            shutil.rmtree(config_folder)
            removed.append(config_folder)
        else:
            logger.warning(
                f"Leftover files (not matched to a session config) kept in {config_folder}: "
                f"{[p.name for p in leftovers]}"
            )

    if data_folder.exists():
        for test_root in sorted(
            data_folder.iterdir(), key=lambda p: p.name, reverse=True
        ):
            if not test_root.is_dir():
                continue
            entries = list(test_root.iterdir())
            if not entries:
                shutil.rmtree(test_root)
                removed.append(test_root)
            else:
                leftover_names = sorted(p.name for p in entries)
                logger.warning(
                    f"Unmoved data (not part of the psychometric test mapping) kept in "
                    f"{test_root}: {leftover_names}"
                )
        if not any(data_folder.iterdir()):
            shutil.rmtree(data_folder)
            removed.append(data_folder)

    if removed:
        logger.info(
            "Removed from source after restructure: "
            + ", ".join(str(p) for p in removed)
        )


def main():
    parser = argparse.ArgumentParser(
        description="Fix the structure of psychometric tests in a data collection folder."
    )
    parser.add_argument(
        "--config_folder",
        type=str,
        help="Path to the folder containing the psychometric tests configuration files.",
        default=None,
    )
    parser.add_argument(
        "--data_folder",
        type=str,
        help="Path to the folder containing the data collection.",
        default=None,
    )
    parser.add_argument(
        "--out_folder",
        type=str,
        help="Path to the session folder where the restructured data / user folders will be saved.",
        default=None,
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Only run sanity checks without restructuring data.",
    )
    parser.add_argument(
        "--restructured",
        action="store_true",
        help="Run sanity checks assuming data is already restructured.",
    )
    args = parser.parse_args()

    config_p = Path(args.config_folder) if args.config_folder else None
    data_p = Path(args.data_folder) if args.data_folder else None
    out_p = Path(args.out_folder) if args.out_folder else None

    from preprocessing import settings

    settings.load()

    if config_p is None:
        config_p = settings.PSYM_PARTICIPANT_CONFIGS
    if data_p is None:
        data_p = settings.PSYM_CORE_DATA
    if out_p is None:
        out_p = settings.PSYCHOMETRIC_TESTS_DIR

    if args.check_only:
        print(f"Running sanity check on data: {data_p} with configs: {config_p}")
        validate_psychometric_data(config_p, data_p, is_restructured=args.restructured)
        return

    print(
        f"Restructuring psychometric tests data from \ndata_folder: {data_p}\n"
        f"to out_folder: {out_p}\nwith config_folder: {config_p}"
    )

    fix_psychometric_tests_structure(config_p, data_p, out_p)
