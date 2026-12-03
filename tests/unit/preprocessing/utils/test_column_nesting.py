import warnings

import polars as pl
import pymovements as pm

from preprocessing.utils.column_nesting import (
    get_nested_columns,
    unnest_frame_if_nested,
    unnest_if_nested,
)


def test_get_nested_columns_detects_list_columns():
    frame = pl.DataFrame(
        {
            "pixel": [[1.0, 2.0]],
            "time": [1.0],
        }
    )

    assert get_nested_columns(frame) == ["pixel"]


def test_get_nested_columns_restricts_to_requested_columns():
    frame = pl.DataFrame(
        {
            "pixel": [[1.0, 2.0]],
            "position": [[3.0, 4.0]],
            "time": [1.0],
        }
    )

    assert get_nested_columns(frame, ["position", "time"]) == ["position"]


def test_get_nested_columns_ignores_missing_columns():
    frame = pl.DataFrame({"time": [1.0]})

    assert get_nested_columns(frame, ["pixel"]) == []


def test_unnest_frame_if_nested_returns_unnested_frame():
    frame = pl.DataFrame(
        {
            "pixel": [[100.0, 200.0]],
            "time": [1.0],
        }
    )

    result = unnest_frame_if_nested(frame, ["pixel"])

    assert "pixel" not in result.columns
    assert result["pixel_x"].to_list() == [100.0]
    assert result["pixel_y"].to_list() == [200.0]
    assert result["time"].to_list() == [1.0]


def test_unnest_frame_if_nested_returns_flat_frame_unchanged():
    frame = pl.DataFrame({"time": [1.0], "pixel_x": [100.0], "pixel_y": [200.0]})

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = unnest_frame_if_nested(frame, ["pixel"])

    assert result.equals(frame)


def test_unnest_if_nested_unnests_list_column():
    events = pm.Events(
        pl.DataFrame(
            {
                "name": ["fixation"],
                "location": [[100.0, 200.0]],
            }
        )
    )

    changed = unnest_if_nested(events, events.frame, ["location"])

    assert changed is True
    assert "location" not in events.frame.columns
    assert events.frame["location_x"].to_list() == [100.0]
    assert events.frame["location_y"].to_list() == [200.0]


def test_unnest_if_nested_is_noop_for_flat_columns():
    events = pm.Events(
        pl.DataFrame(
            {
                "name": ["fixation"],
                "location_x": [100.0],
                "location_y": [200.0],
            }
        )
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        changed = unnest_if_nested(events, events.frame, ["location"])

    assert changed is False
    assert "location" not in events.frame.columns
    assert {"location_x", "location_y"}.issubset(events.frame.columns)
