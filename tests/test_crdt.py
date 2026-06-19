# ============================================================
# tests/test_crdt.py
# Real-Time Collaboration Whiteboard — CRDT Service Unit Tests
# ============================================================

"""
Pure unit tests for the CRDT service functions.
These do not require any database or HTTP server — they test
vector clock operations and merge logic directly.
"""

import pytest

from backend.services.crdt_service import (
    clock_sum,
    compare_clocks,
    increment_clock,
    merge_clocks,
    merge_elements,
)


# ── increment_clock Tests ──────────────────────────────────

class TestIncrementClock:
    def test_increment_empty_clock(self):
        """Incrementing an empty clock should create a counter at 1."""
        result = increment_clock({}, "user_a")
        assert result == {"user_a": 1}

    def test_increment_existing_counter(self):
        """Incrementing an existing counter should add 1."""
        result = increment_clock({"user_a": 3}, "user_a")
        assert result == {"user_a": 4}

    def test_increment_does_not_modify_original(self):
        """Incrementing should return a new dict, not modify the original."""
        original = {"user_a": 1}
        result = increment_clock(original, "user_a")
        assert original == {"user_a": 1}  # unchanged
        assert result == {"user_a": 2}

    def test_increment_preserves_other_users(self):
        """Other users' counters should be preserved."""
        result = increment_clock({"user_a": 2, "user_b": 5}, "user_a")
        assert result == {"user_a": 3, "user_b": 5}


# ── merge_clocks Tests ────────────────────────────────────

class TestMergeClocks:
    def test_merge_identical_clocks(self):
        """Merging identical clocks should return the same clock."""
        a = {"user_a": 3, "user_b": 2}
        b = {"user_a": 3, "user_b": 2}
        result = merge_clocks(a, b)
        assert result == {"user_a": 3, "user_b": 2}

    def test_merge_takes_max(self):
        """Merge should take the component-wise maximum."""
        a = {"user_a": 3, "user_b": 1}
        b = {"user_a": 1, "user_b": 5}
        result = merge_clocks(a, b)
        assert result == {"user_a": 3, "user_b": 5}

    def test_merge_handles_missing_keys(self):
        """Merge should handle keys present in only one clock."""
        a = {"user_a": 3}
        b = {"user_b": 2}
        result = merge_clocks(a, b)
        assert result == {"user_a": 3, "user_b": 2}

    def test_merge_empty_clocks(self):
        """Merging two empty clocks returns empty."""
        assert merge_clocks({}, {}) == {}

    def test_merge_one_empty(self):
        """Merging with an empty clock returns the non-empty one."""
        result = merge_clocks({"user_a": 5}, {})
        assert result == {"user_a": 5}


# ── compare_clocks Tests ──────────────────────────────────

class TestCompareClocks:
    def test_a_dominates_b(self):
        """A should dominate B when all components >=, at least one >."""
        a = {"user_a": 3, "user_b": 2}
        b = {"user_a": 1, "user_b": 2}
        assert compare_clocks(a, b) == 1

    def test_b_dominates_a(self):
        """B should dominate A when all its components >=, at least one >."""
        a = {"user_a": 1, "user_b": 1}
        b = {"user_a": 3, "user_b": 2}
        assert compare_clocks(a, b) == -1

    def test_concurrent(self):
        """Clocks are concurrent when neither dominates."""
        a = {"user_a": 3, "user_b": 1}
        b = {"user_a": 1, "user_b": 3}
        assert compare_clocks(a, b) == 0

    def test_identical_clocks(self):
        """Identical clocks are concurrent (neither dominates)."""
        a = {"user_a": 2, "user_b": 2}
        b = {"user_a": 2, "user_b": 2}
        assert compare_clocks(a, b) == 0

    def test_empty_vs_nonempty(self):
        """A non-empty clock dominates an empty one."""
        assert compare_clocks({"user_a": 1}, {}) == 1
        assert compare_clocks({}, {"user_a": 1}) == -1

    def test_both_empty(self):
        """Two empty clocks are concurrent."""
        assert compare_clocks({}, {}) == 0

    def test_disjoint_keys(self):
        """Clocks with completely different keys are concurrent."""
        a = {"user_a": 1}
        b = {"user_b": 1}
        assert compare_clocks(a, b) == 0


# ── clock_sum Tests ────────────────────────────────────────

class TestClockSum:
    def test_empty_clock(self):
        assert clock_sum({}) == 0

    def test_single_user(self):
        assert clock_sum({"user_a": 5}) == 5

    def test_multiple_users(self):
        assert clock_sum({"user_a": 3, "user_b": 7, "user_c": 2}) == 12


# ── merge_elements Tests ──────────────────────────────────

class TestMergeElements:
    def test_no_local_state(self):
        """When local state is None, incoming always wins."""
        incoming = {
            "data": {"x": 10, "y": 20},
            "vector_clock": {"user_a": 1},
            "user_id": "user_a",
        }
        resolved, should_apply = merge_elements(None, incoming)
        assert should_apply is True

    def test_incoming_dominates(self):
        """Incoming with a strictly greater clock should win."""
        local = {
            "data": {"x": 0, "y": 0},
            "vector_clock": {"user_a": 1},
            "created_by": "user_a",
        }
        incoming = {
            "data": {"x": 50, "y": 50},
            "vector_clock": {"user_a": 2},
            "user_id": "user_a",
        }
        resolved, should_apply = merge_elements(local, incoming)
        assert should_apply is True
        assert resolved["data"] == {"x": 50, "y": 50}

    def test_local_dominates(self):
        """Local with a strictly greater clock should keep local."""
        local = {
            "data": {"x": 100, "y": 100},
            "vector_clock": {"user_a": 5},
            "created_by": "user_a",
        }
        incoming = {
            "data": {"x": 0, "y": 0},
            "vector_clock": {"user_a": 2},
            "user_id": "user_a",
        }
        resolved, should_apply = merge_elements(local, incoming)
        assert should_apply is False

    def test_concurrent_lww_by_sum(self):
        """Concurrent edits with different sums — higher sum wins."""
        local = {
            "data": {"color": "red"},
            "vector_clock": {"user_a": 3, "user_b": 1},  # sum = 4
            "created_by": "user_a",
        }
        incoming = {
            "data": {"color": "blue"},
            "vector_clock": {"user_a": 1, "user_b": 5},  # sum = 6
            "user_id": "user_b",
        }
        resolved, should_apply = merge_elements(local, incoming)
        assert should_apply is True
        assert resolved["data"]["color"] == "blue"

    def test_concurrent_lww_tiebreak_by_user_id(self):
        """Concurrent edits with equal sums — higher user_id wins."""
        local = {
            "data": {"color": "red"},
            "vector_clock": {"user_a": 2, "user_b": 1},  # sum = 3
            "created_by": "user_a",
        }
        incoming = {
            "data": {"color": "blue"},
            "vector_clock": {"user_a": 1, "user_b": 2},  # sum = 3
            "user_id": "user_b",
        }
        # "user_b" >= "user_a" → incoming wins
        resolved, should_apply = merge_elements(local, incoming)
        assert should_apply is True

    def test_concurrent_lww_tiebreak_local_wins(self):
        """Concurrent edits with equal sums — lower user_id loses."""
        local = {
            "data": {"color": "red"},
            "vector_clock": {"user_a": 1, "user_b": 2},  # sum = 3
            "created_by": "user_b",
        }
        incoming = {
            "data": {"color": "blue"},
            "vector_clock": {"user_a": 2, "user_b": 1},  # sum = 3
            "user_id": "user_a",
        }
        # "user_a" < "user_b" → local wins
        resolved, should_apply = merge_elements(local, incoming)
        assert should_apply is False
