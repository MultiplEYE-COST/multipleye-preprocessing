import re
from unittest.mock import patch

import polars as pl
import pymovements as pm
import pytest

from preprocessing.answers.msg_parser import parse_answers_from_messages
from preprocessing.config import settings
from preprocessing.data_collection.stimulus import LabConfig
from preprocessing.io.load import (
    _duration_to_ms,
    _normalize_mixed_eye_gaze,
    load_gaze_data,
)
from preprocessing.models.sid import Sid


@pytest.fixture
def synthetic_asc(tmp_path):
    path = tmp_path / "synthetic.asc"
    content = """** CONVERTED FROM synthetic.edf
MSG 1000 start_recording_trial_1_stimulus_Lit_MagicMountain_6_page_1
MSG 1500 start_recording_trial_1_stimulus_Lit_MagicMountain_6_question_6111
MSG 2000 trial_1_stimulus_Lit_MagicMountain_6_question_6111_preliminary_answer_distractor_a_key
MSG 2500 trial_1_stimulus_Lit_MagicMountain_6_question_6111_preliminary_answer_target_key
MSG 3000 trial_1_stimulus_Lit_MagicMountain_6_question_6111_preliminary_answer_final_confirmation
MSG 3001 question_screen_image_offset
MSG 3001 trial_1_stimulus_Lit_MagicMountain_6_question_6111_final_answer_given_is_target_key
MSG 3001 trial_1_stimulus_Lit_MagicMountain_6_question_6111_answer_given_is_correct:True
MSG 3005 stop_recording_trial_1_stimulus_Lit_MagicMountain_6_question_6111
1000 500.0 500.0 100.0 .
1500 500.0 500.0 100.0 .
2000 500.0 500.0 100.0 .
3000 500.0 500.0 100.0 .
"""
    path.write_text(content)
    return path


@pytest.fixture
def lab_config():
    return LabConfig(
        screen_resolution=(1920, 1080),
        screen_size_cm=(50.0, 30.0),
        screen_distance_cm=60.0,
        image_resolution=(1920, 1080),
        image_size_cm=(50.0, 30.0),
        name_eye_tracker="EyeLink 1000 Plus",
        sampling_frequency_hz=1000.0,
    )


@pytest.mark.filterwarnings("ignore:No metadata found")
@pytest.mark.filterwarnings("ignore:No samples configuration found")
@pytest.mark.filterwarnings("ignore:No recording configuration found")
@pytest.mark.filterwarnings("ignore:No screen resolution found")
@pytest.mark.filterwarnings("ignore:No sampling rate found")
@pytest.mark.filterwarnings("ignore:No tracked eye information found")
@pytest.mark.filterwarnings("ignore:No mount configuration found")
@pytest.mark.filterwarnings("ignore:No eye tracker vendor found")
@pytest.mark.filterwarnings("ignore:No eye tracker model found")
@pytest.mark.filterwarnings("ignore:No eye tracker software version found")
def test_experiment_msg_patterns_include_quality_lines() -> None:
    lines = [
        "!CAL CALIBRATION HV9 L LEFT GOOD",
        "!CAL VALIDATION HV9 L LEFT GOOD ERROR 0.13 avg. 0.60 max",
        "!CAL VALIDATION L ABORTED",
    ]
    for line in lines:
        assert any(
            re.match(pattern, line) for pattern in settings.EXPERIMENT_MSG_PATTERNS
        ), line


def test_load_gaze_data_with_messages(synthetic_asc, lab_config):
    # Load with messages=True
    gaze = load_gaze_data(
        asc_file=synthetic_asc,
        lab_config=lab_config,
        sid=Sid("001_SV_CH_Zurich_S1_ET1"),
        messages=True,
    )

    # Assertions
    assert gaze.messages is not None
    assert isinstance(gaze.messages, pl.DataFrame)
    assert "time" in gaze.messages.columns
    assert "content" in gaze.messages.columns

    # Assert at least some answer-related messages are present
    answer_msgs = gaze.messages.filter(
        pl.col("content").str.contains(
            "question_.*_preliminary|question_.*_final|answer_given_is_correct"
        )
    )
    assert len(answer_msgs) > 0


@pytest.mark.filterwarnings("ignore:No metadata found")
@pytest.mark.filterwarnings("ignore:No samples configuration found")
@pytest.mark.filterwarnings("ignore:No recording configuration found")
@pytest.mark.filterwarnings("ignore:No screen resolution found")
@pytest.mark.filterwarnings("ignore:No sampling rate found")
@pytest.mark.filterwarnings("ignore:No tracked eye information found")
@pytest.mark.filterwarnings("ignore:No mount configuration found")
@pytest.mark.filterwarnings("ignore:No eye tracker vendor found")
@pytest.mark.filterwarnings("ignore:No eye tracker model found")
@pytest.mark.filterwarnings("ignore:No eye tracker software version found")
def test_load_gaze_data_without_messages(synthetic_asc, lab_config):
    # Load with messages=False (default)
    gaze = load_gaze_data(
        asc_file=synthetic_asc,
        lab_config=lab_config,
        sid=Sid("001_SV_CH_Zurich_S1_ET1"),
    )

    # Assertions
    assert gaze.messages is None


@pytest.mark.filterwarnings("ignore:No metadata found")
@pytest.mark.filterwarnings("ignore:No samples configuration found")
@pytest.mark.filterwarnings("ignore:No recording configuration found")
@pytest.mark.filterwarnings("ignore:No screen resolution found")
@pytest.mark.filterwarnings("ignore:No sampling rate found")
@pytest.mark.filterwarnings("ignore:No tracked eye information found")
@pytest.mark.filterwarnings("ignore:No mount configuration found")
@pytest.mark.filterwarnings("ignore:No eye tracker vendor found")
@pytest.mark.filterwarnings("ignore:No eye tracker model found")
@pytest.mark.filterwarnings("ignore:No eye tracker software version found")
def test_load_gaze_data_messages_none(synthetic_asc, lab_config):
    # Load with messages=None
    gaze = load_gaze_data(
        asc_file=synthetic_asc,
        lab_config=lab_config,
        sid=Sid("001_SV_CH_Zurich_S1_ET1"),
        messages=None,
    )

    # Assertions
    assert gaze.messages is None


@pytest.mark.filterwarnings("ignore:No metadata found")
@pytest.mark.filterwarnings("ignore:No samples configuration found")
@pytest.mark.filterwarnings("ignore:No recording configuration found")
@pytest.mark.filterwarnings("ignore:No screen resolution found")
@pytest.mark.filterwarnings("ignore:No sampling rate found")
@pytest.mark.filterwarnings("ignore:No tracked eye information found")
@pytest.mark.filterwarnings("ignore:No mount configuration found")
@pytest.mark.filterwarnings("ignore:No eye tracker vendor found")
@pytest.mark.filterwarnings("ignore:No eye tracker model found")
@pytest.mark.filterwarnings("ignore:No eye tracker software version found")
def test_load_gaze_data_with_patterns(synthetic_asc, lab_config):
    # Load with specific patterns
    gaze = load_gaze_data(
        asc_file=synthetic_asc,
        lab_config=lab_config,
        sid=Sid("001_SV_CH_Zurich_S1_ET1"),
        messages=settings.EXPERIMENT_MSG_PATTERNS,
    )

    # Assertions
    assert gaze.messages is not None
    # EXPERIMENT_MSG_PATTERNS now includes start_recording_.* so page_1 messages
    # are expected along with question messages
    assert gaze.messages["content"].str.contains("page_1").any()
    # Question start should be here
    assert gaze.messages["content"].str.contains("question_6111").any()


@pytest.mark.filterwarnings("ignore")
def test_load_gaze_data_keeps_duration_time_and_parses_answers(
    synthetic_asc, lab_config
):
    """Regression test: pymovements Duration message times must be parseable.

    pymovements 0.29 stores message time as ``pl.Duration`` (pymovements#1637).
    The parser used to call ``float()`` on the scalar, which raised
    ``TypeError`` for ``datetime.timedelta`` values.
    """
    gaze = load_gaze_data(
        asc_file=synthetic_asc,
        lab_config=lab_config,
        sid=Sid("001_SV_CH_Zurich_S1_ET1"),
        messages=settings.EXPERIMENT_MSG_PATTERNS,
    )

    assert gaze.messages.schema["time"] == pl.Duration

    parsed = parse_answers_from_messages(gaze.messages)

    assert len(parsed) == 1
    assert parsed.row(0, named=True)["question_onset_ts"] == 1500.0


@pytest.mark.filterwarnings("ignore:No metadata found")
@pytest.mark.filterwarnings("ignore:No samples configuration found")
@pytest.mark.filterwarnings("ignore:No recording configuration found")
@pytest.mark.filterwarnings("ignore:No screen resolution found")
@pytest.mark.filterwarnings("ignore:No sampling rate found")
@pytest.mark.filterwarnings("ignore:No tracked eye information found")
@pytest.mark.filterwarnings("ignore:No mount configuration found")
@pytest.mark.filterwarnings("ignore:No eye tracker vendor found")
@pytest.mark.filterwarnings("ignore:No eye tracker model found")
@pytest.mark.filterwarnings("ignore:No eye tracker software version found")
def test_load_gaze_data_captures_rating_and_validation_messages(tmp_path, lab_config):
    """Regression test: rating/validation messages must survive message filtering.

    PR #204 filtered messages through EXPERIMENT_MSG_PATTERNS without including
    ``showing_*`` rating screens or ``validation_before_stimulus``, so the sanity
    check reported them as missing even though they are present in the ASC file.
    """
    path = tmp_path / "synthetic.asc"
    content = """** CONVERTED FROM synthetic.edf
MSG 1000 start_recording_trial_1_stimulus_Lit_MagicMountain_6_page_1
MSG 1500 stop_recording_trial_1_stimulus_Lit_MagicMountain_6_page_1
MSG 2000 start_recording_trial_1_subject_difficulty_screen
MSG 2500 showing_subject_difficulty_screen
MSG 3000 showing_familiarity_rating_screen_1
MSG 3500 validation_before_stimulus
1000 500.0 500.0 100.0 .
1500 500.0 500.0 100.0 .
"""
    path.write_text(content)

    gaze = load_gaze_data(
        asc_file=path,
        lab_config=lab_config,
        sid=Sid("001_SV_CH_Zurich_S1_ET1"),
        messages=settings.EXPERIMENT_MSG_PATTERNS,
    )

    contents = gaze.messages["content"].to_list()
    assert "showing_subject_difficulty_screen" in contents
    assert "showing_familiarity_rating_screen_1" in contents
    assert "validation_before_stimulus" in contents


@pytest.mark.filterwarnings("ignore")
def test_load_gaze_data_validates_parsed_asc(synthetic_asc, lab_config):
    with patch("preprocessing.io.load.validate_asc_parsing") as mock_validate:
        load_gaze_data(
            asc_file=synthetic_asc,
            lab_config=lab_config,
            sid=Sid("001_SV_CH_Zurich_S1_ET1"),
            messages=settings.EXPERIMENT_MSG_PATTERNS,
        )

    mock_validate.assert_called_once()
    assert mock_validate.call_args.kwargs["session_id"] == "001_SV_CH_Zurich_S1_ET1"


@pytest.mark.filterwarnings("ignore")
def test_load_gaze_data_stores_session_id_as_metadata(synthetic_asc, lab_config):
    """The session identifier is stored as metadata, not as a sample column.

    It is constant for the whole session and no code reads a ``session`` column,
    so passing it via ``add_columns`` only duplicated it across all samples.
    """
    sid = Sid("001_SV_CH_Zurich_S1_ET1")

    gaze = load_gaze_data(
        asc_file=synthetic_asc,
        lab_config=lab_config,
        sid=sid,
    )

    assert gaze.metadata["session"] == str(sid)
    assert "session" not in gaze.samples.columns


def _mixed_eye_gaze() -> pm.Gaze:
    """Build a 4-component gaze with right-only and left-only blocks."""
    samples = pl.DataFrame(
        {
            "time": pl.Series([0, 1, 2, 3], dtype=pl.Duration("us")),
            "trial": ["trial_1"] * 4,
            "page": ["page_1"] * 4,
            "x_left": [None, None, 510.0, 511.0],
            "y_left": [None, None, 510.0, 511.0],
            "x_right": [500.0, 501.0, None, None],
            "y_right": [500.0, 501.0, None, None],
            "pupil_left": [None, None, 110.0, 111.0],
            "pupil_right": [100.0, 101.0, None, None],
        }
    )

    gaze = pm.Gaze(
        samples,
        trial_columns=["trial", "page"],
        pixel_columns=["x_left", "y_left", "x_right", "y_right"],
    )
    gaze.samples = gaze.samples.with_columns(
        pl.concat_list([pl.col("pupil_left"), pl.col("pupil_right")]).alias("pupil")
    ).drop("pupil_left", "pupil_right")
    assert gaze.n_components == 4
    return gaze


def test_normalize_mixed_eye_gaze_coalesces_left_and_right(caplog):
    gaze = _mixed_eye_gaze()

    _normalize_mixed_eye_gaze(gaze, session_id="037_TR_TR_1_ET1")

    assert gaze.n_components == 2
    assert gaze.samples["pixel"].to_list() == [
        [500.0, 500.0],
        [501.0, 501.0],
        [510.0, 510.0],
        [511.0, 511.0],
    ]
    assert gaze.samples["pixel"].list.len().unique().to_list() == [2]
    assert gaze.samples["pupil"].to_list() == [100.0, 101.0, 110.0, 111.0]
    assert gaze.samples["pupil"].dtype == pl.Float64
    assert "2 left" in caplog.text
    assert "2 right" in caplog.text


def test_normalize_mixed_eye_gaze_rejects_simultaneous_eyes():
    samples = pl.DataFrame(
        {
            "time": pl.Series([0], dtype=pl.Duration("us")),
            "trial": ["trial_1"],
            "page": ["page_1"],
            "x_left": [100.0],
            "y_left": [100.0],
            "x_right": [200.0],
            "y_right": [200.0],
        }
    )
    gaze = pm.Gaze(
        samples,
        trial_columns=["trial", "page"],
        pixel_columns=["x_left", "y_left", "x_right", "y_right"],
    )

    with pytest.raises(ValueError, match="both left and right"):
        _normalize_mixed_eye_gaze(gaze, session_id="037_TR_TR_1_ET1")


def test_normalize_mixed_eye_gaze_leaves_monocular_gaze_unchanged():
    samples = pl.DataFrame(
        {
            "time": pl.Series([0, 1], dtype=pl.Duration("us")),
            "x": [100.0, 101.0],
            "y": [200.0, 201.0],
        }
    )
    gaze = pm.Gaze(samples, pixel_columns=["x", "y"])
    original = gaze.samples.clone()

    _normalize_mixed_eye_gaze(gaze, session_id="001_SV_CH_Zurich_S1_ET1")

    assert gaze.n_components == 2
    assert gaze.samples.equals(original)


@pytest.mark.filterwarnings("ignore")
def test_load_gaze_data_normalizes_mixed_eye_asc(tmp_path, lab_config):
    path = tmp_path / "mixed_eye.asc"
    content = """** CONVERTED FROM synthetic.edf
START 1000 RIGHT SAMPLES EVENTS
SAMPLES GAZE RIGHT RATE 1000.00 TRACKING CR FILTER 2
MSG 1000 start_recording_trial_1_stimulus_Lit_MagicMountain_6_page_1
1000 500.0 500.0 100.0 .
1001 501.0 501.0 101.0 .
END 1001 SAMPLES EVENTS RES 1920 1080
START 2000 LEFT SAMPLES EVENTS
SAMPLES GAZE LEFT RATE 1000.00 TRACKING CR FILTER 2
MSG 2000 start_recording_trial_1_stimulus_Lit_MagicMountain_6_page_1
2000 510.0 510.0 110.0 .
2001 511.0 511.0 111.0 .
END 2001 SAMPLES EVENTS RES 1920 1080
MSG 3000 stop_recording_trial_1_stimulus_Lit_MagicMountain_6_page_1
"""
    path.write_text(content)

    gaze = load_gaze_data(
        asc_file=path,
        lab_config=lab_config,
        sid=Sid("037_TR_TR_1_ET1"),
    )

    assert gaze.n_components == 2
    assert gaze.samples["pixel"].list.len().unique().to_list() == [2]
    assert gaze.samples["pixel"].to_list() == [
        [500.0, 500.0],
        [501.0, 501.0],
        [510.0, 510.0],
        [511.0, 511.0],
    ]
    assert gaze.samples["pupil"].to_list() == [100.0, 101.0, 110.0, 111.0]


def test_duration_to_ms_handles_duration_dtype():
    frame = pl.DataFrame(
        {
            "duration": pl.Series(
                "duration",
                [1000, 2000],
                dtype=pl.Duration("us"),
            )
        }
    )

    result = frame.select(_duration_to_ms(frame).alias("duration_ms"))

    assert result["duration_ms"].to_list() == [1, 2]


def test_duration_to_ms_leaves_numeric_duration_unchanged():
    frame = pl.DataFrame({"duration": [100, 200]})

    result = frame.select(_duration_to_ms(frame).alias("duration_ms"))

    assert result["duration_ms"].to_list() == [100, 200]


def test_blink_loss_ratio_is_scalar_with_trial_columns():
    import pymovements as pm
    from pymovements import transforms

    samples = pl.DataFrame(
        {
            "time": [0.0, 1.0, 2.0, 3.0, 4.0, 5.0],
            "x": [0.0] * 6,
            "y": [0.0] * 6,
            "trial": ["trial_1"] * 6,
            "stimulus": ["stim"] * 6,
            "page": ["page_1"] * 6,
        }
    )
    events = pm.Events(
        pl.DataFrame(
            {
                "name": ["blink_eyelink", "blink_eyelink"],
                "onset": [1.0, 4.0],
                "duration": [2.0, 2.0],
                "trial": ["trial_1", "trial_1"],
                "stimulus": ["stim", "stim"],
                "page": ["page_1", "page_1"],
            }
        ),
        trial_columns=["trial", "stimulus", "page"],
    )
    gaze = pm.Gaze(
        samples,
        trial_columns=["trial", "stimulus", "page"],
        pixel_columns=["x", "y"],
    )
    gaze.events = events

    sr = 1000.0
    expr = transforms.events2timeratio(
        events=gaze.events.frame,
        samples=gaze.samples,
        name="blink_eyelink",
        trial_columns=None,
        sampling_rate=sr,
    )
    result = gaze.samples.select(expr)

    assert result.height == 1
