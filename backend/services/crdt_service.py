# ============================================================
# backend/services/crdt_service.py
# Real-Time Collaboration Whiteboard — Simplified CRDT Merge
# ============================================================

"""
Implements a simplified Conflict-free Replicated Data Type (CRDT) based on
vector clocks with last-write-wins (LWW) semantics for concurrent edits
to the same canvas element.

Vector Clock Rules:
  - Each user maintains their own counter in the vector clock dict.
  - On every local operation, the user increments their own counter.
  - On receiving a remote operation, merge the incoming vector clock
    with the local one by taking component-wise maximums.
  - To determine ordering: if clock A dominates clock B (every component
    of A >= corresponding component of B, with at least one strictly >),
    then A happened after B. Otherwise they are concurrent and we use
    LWW by timestamp or user_id tie-breaking.
"""

from typing import Any, Dict, Optional, Tuple

from backend.utils.logger import get_logger

logger = get_logger(__name__)


def increment_clock(vector_clock: Dict[str, int], user_id: str) -> Dict[str, int]:
    """
    Increment the user's counter in the vector clock.

    Args:
        vector_clock: Current vector clock state.
        user_id: The user performing the operation.

    Returns:
        New vector clock with the user's counter incremented.
    """
    new_clock = dict(vector_clock)
    new_clock[user_id] = new_clock.get(user_id, 0) + 1
    return new_clock


def merge_clocks(clock_a: Dict[str, int], clock_b: Dict[str, int]) -> Dict[str, int]:
    """
    Merge two vector clocks by taking component-wise maximums.

    Args:
        clock_a: First vector clock.
        clock_b: Second vector clock.

    Returns:
        Merged vector clock.
    """
    merged = dict(clock_a)
    for user_id, count in clock_b.items():
        merged[user_id] = max(merged.get(user_id, 0), count)
    return merged


def compare_clocks(clock_a: Dict[str, int], clock_b: Dict[str, int]) -> int:
    """
    Compare two vector clocks to determine causal ordering.

    Returns:
         1 if clock_a happened after clock_b (A dominates B)
        -1 if clock_b happened after clock_a (B dominates A)
         0 if they are concurrent (neither dominates)
    """
    all_keys = set(clock_a.keys()) | set(clock_b.keys())

    a_greater = False
    b_greater = False

    for key in all_keys:
        val_a = clock_a.get(key, 0)
        val_b = clock_b.get(key, 0)

        if val_a > val_b:
            a_greater = True
        elif val_b > val_a:
            b_greater = True

    if a_greater and not b_greater:
        return 1   # A dominates B → A happened after B
    elif b_greater and not a_greater:
        return -1  # B dominates A → B happened after A
    else:
        return 0   # Concurrent


def clock_sum(clock: Dict[str, int]) -> int:
    """Return the sum of all counters in a vector clock (used for LWW tie-breaking)."""
    return sum(clock.values())


def merge_elements(
    local_state: Optional[Dict[str, Any]],
    incoming_event: Dict[str, Any],
) -> Tuple[Dict[str, Any], bool]:
    """
    Merge an incoming draw event with the local (server-side) element state
    using vector clock comparison and last-write-wins semantics.

    Args:
        local_state: Current element state from the database (or None if new).
        incoming_event: The incoming event's payload and vector clock.

    Returns:
        Tuple of (resolved_state, should_apply):
            - resolved_state: The winning element data.
            - should_apply: True if the incoming event should be applied.
    """
    # If no local state, the incoming event always wins
    if local_state is None:
        return incoming_event, True

    local_clock = local_state.get("vector_clock", {})
    incoming_clock = incoming_event.get("vector_clock", {})

    comparison = compare_clocks(incoming_clock, local_clock)

    if comparison == 1:
        # Incoming happened after local → apply incoming
        merged_clock = merge_clocks(local_clock, incoming_clock)
        resolved = dict(incoming_event)
        resolved["vector_clock"] = merged_clock
        logger.debug("CRDT merge: incoming wins (dominates local)")
        return resolved, True

    elif comparison == -1:
        # Local happened after incoming → keep local
        logger.debug("CRDT merge: local wins (dominates incoming)")
        return local_state, False

    else:
        # Concurrent edits → LWW by clock sum, then user_id as tie-breaker
        incoming_sum = clock_sum(incoming_clock)
        local_sum = clock_sum(local_clock)

        if incoming_sum > local_sum:
            merged_clock = merge_clocks(local_clock, incoming_clock)
            resolved = dict(incoming_event)
            resolved["vector_clock"] = merged_clock
            logger.debug("CRDT merge: incoming wins (LWW by sum)")
            return resolved, True
        elif incoming_sum < local_sum:
            logger.debug("CRDT merge: local wins (LWW by sum)")
            return local_state, False
        else:
            # Tie-break by user_id (lexicographic)
            incoming_user = incoming_event.get("user_id", "")
            local_user = local_state.get("created_by", local_state.get("user_id", ""))
            if str(incoming_user) >= str(local_user):
                merged_clock = merge_clocks(local_clock, incoming_clock)
                resolved = dict(incoming_event)
                resolved["vector_clock"] = merged_clock
                logger.debug("CRDT merge: incoming wins (LWW by user_id tie-break)")
                return resolved, True
            else:
                logger.debug("CRDT merge: local wins (LWW by user_id tie-break)")
                return local_state, False
