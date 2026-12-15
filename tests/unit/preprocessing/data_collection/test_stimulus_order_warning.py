"""Tests for classifying completed stimuli against the expected order."""

import pytest

from preprocessing.data_collection.multipleye_data_collection import (
    _stimulus_order_warning,
)

# Participant 50 from the Nuuk collection, stimulus order version 105.
EXPECTED = [13, 7, 11, 4, 6, 2, 1, 8, 10, 9, 3, 12]
SESSION = "050_KL_DK_1_ET1"


def test_exact_match_has_no_warning() -> None:
    assert _stimulus_order_warning(SESSION, EXPECTED, EXPECTED.copy()) is None


def test_strict_prefix_reports_interrupted_session() -> None:
    completed = EXPECTED[:9]

    warning = _stimulus_order_warning(SESSION, EXPECTED, completed)

    assert warning is not None
    assert SESSION in warning
    assert "completed only 9 of 12 stimuli" in warning
    assert "interrupted" in warning
    assert "verify the completed stimuli against the session documentation" in warning
    assert "do not match" not in warning


@pytest.mark.parametrize(
    "completed",
    [
        EXPECTED[:5] + EXPECTED[6:],  # missing stimulus in the middle
        [EXPECTED[0], *reversed(EXPECTED[1:])],  # different order
        EXPECTED[:9] + [99],  # unknown stimulus
        [*EXPECTED, 5],  # extra completed entry
        EXPECTED[1:],  # suffix instead of prefix
    ],
)
def test_non_prefix_differences_report_mismatch(completed: list[int]) -> None:
    warning = _stimulus_order_warning(SESSION, EXPECTED, completed)

    assert warning is not None
    assert "do not match" in warning
    assert "interrupted" not in warning


def test_empty_completed_list_reports_incomplete_session() -> None:
    warning = _stimulus_order_warning(SESSION, EXPECTED, [])

    assert warning is not None
    assert "completed only 0 of 12 stimuli" in warning
    assert "interrupted" in warning
