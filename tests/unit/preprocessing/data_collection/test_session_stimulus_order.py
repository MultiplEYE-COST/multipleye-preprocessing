"""Tests for expected versus completed stimulus order semantics."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pandas as pd
import pytest

from preprocessing.data_collection.merid_data_collection import MeridDataCollection
from preprocessing.data_collection.multipleye_data_collection import (
    MultipleyeDataCollection,
)

SESSION = "001_EN_UK_1_ET1"
ORDER = [13, 7, 11, 4, 6, 2, 1, 8, 10, 9, 3, 12]


def _frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "version_number": [105],
            "participant_id": [1],
            **{f"trial_{i}": [value] for i, value in enumerate(ORDER, start=1)},
        }
    )


def _collection(
    completed_ids: list[int] | None = None,
    crashed: bool = False,
    session: str = SESSION,
):
    collection = object.__new__(MultipleyeDataCollection)
    collection.logger = MagicMock()
    collection.sessions = {
        session: SimpleNamespace(completed_stimuli_ids=completed_ids or [])
    }
    collection.skipped_sessions = {}
    collection.crashed_session_ids = ["001"] if crashed else []
    collection.data_collection_name = "test"
    collection._load_stim_order_versions = lambda _: _frame()
    return collection


def test_expected_order_is_full_for_complete_session() -> None:
    collection = _collection()

    order = collection._load_session_stimulus_order(SESSION, 105)

    assert order == ORDER


def test_expected_order_is_full_for_crashed_session() -> None:
    collection = _collection(completed_ids=ORDER[:3], crashed=True)

    order = collection._load_session_stimulus_order(SESSION, 105)

    assert order == ORDER


def test_crashed_session_allows_ordered_subset() -> None:
    collection = _collection(completed_ids=ORDER[2:], crashed=True)

    order = collection._load_session_stimulus_order(SESSION, 105)

    assert order == ORDER


def test_expected_order_is_full_for_start_after_session() -> None:
    session = "001_EN_UK_1_ET1_start_after_trial_1"
    collection = _collection(completed_ids=ORDER[2:], crashed=True, session=session)

    order = collection._load_session_stimulus_order(session, 105)

    assert order == ORDER


def test_crashed_session_rejects_non_subset() -> None:
    collection = _collection(completed_ids=[ORDER[2], ORDER[0]], crashed=True)

    with pytest.raises(ValueError, match="not a subset"):
        collection._load_session_stimulus_order(SESSION, 105)


@pytest.mark.parametrize(
    ("completed", "expected"),
    [
        (ORDER[:3], True),
        (ORDER[2:], True),
        ([ORDER[0], ORDER[2]], True),
        ([ORDER[2], ORDER[0]], False),
        ([ORDER[0], 99], False),
        ([], True),
    ],
)
def test_ordered_subset_helper(completed: list[int], expected: bool) -> None:
    assert (
        MultipleyeDataCollection._is_completed_order_subset(ORDER, completed)
        is expected
    )


def _merid_collection(session: str, completed_ids: list[int]):
    collection = object.__new__(MeridDataCollection)
    collection.logger = MagicMock()
    collection.sessions = {
        session: SimpleNamespace(completed_stimuli_ids=completed_ids)
    }
    collection.skipped_sessions = {}
    collection.crashed_session_ids = ["001"]
    collection.stim_order_versions = _frame()
    return collection


def test_merid_returns_full_split_order_for_crashed_session() -> None:
    session = "001_EN_UK_1_ET1"
    expected = [ORDER[0], *ORDER[2:7]]
    collection = _merid_collection(session, completed_ids=expected[:3])

    order = collection._load_session_stimulus_order(session, 105)

    assert order == expected


def test_merid_rejects_completed_order_outside_split() -> None:
    session = "001_EN_UK_1_ET1"
    collection = _merid_collection(session, completed_ids=ORDER[7:])

    with pytest.raises(ValueError, match="not a subset"):
        collection._load_session_stimulus_order(session, 105)


def test_merid_crashed_skipped_session_uses_skipped_completed_ids() -> None:
    session = "001_EN_UK_1_ET1"
    expected = [ORDER[0], *ORDER[2:7]]
    collection = _merid_collection(session, completed_ids=[])
    collection.sessions = {}
    collection.skipped_sessions = {
        session: SimpleNamespace(completed_stimuli_ids=expected[:3])
    }

    order = collection._load_session_stimulus_order(session, 105)

    assert order == expected
