// ============================================================
// frontend/js/crdt_client.js
// Real-Time Collaboration Whiteboard — Client-Side CRDT Clock
// ============================================================

const CRDTClient = (() => {
  // ── State ────────────────────────────────────────────────
  let vectorClock = {};
  let userId = '';

  // ── Initialization ──────────────────────────────────────
  function init(currentUserId) {
    userId = currentUserId;
    vectorClock = {};
    vectorClock[userId] = 0;
  }

  /**
   * Increment the local user's vector clock counter.
   * Called before sending a local draw event.
   * @returns {Object} The updated vector clock.
   */
  function increment() {
    if (!userId) return { ...vectorClock };
    vectorClock[userId] = (vectorClock[userId] || 0) + 1;
    return { ...vectorClock };
  }

  /**
   * Merge a remote vector clock into the local clock.
   * For each node, take the max of local and remote.
   * @param {Object} remoteClock - The incoming vector clock.
   */
  function merge(remoteClock) {
    if (!remoteClock || typeof remoteClock !== 'object') return;

    const allKeys = new Set([...Object.keys(vectorClock), ...Object.keys(remoteClock)]);
    for (const key of allKeys) {
      vectorClock[key] = Math.max(vectorClock[key] || 0, remoteClock[key] || 0);
    }
  }

  /**
   * Compare two vector clocks.
   * Returns:
   *   1  if a dominates b (a happened after b)
   *  -1  if b dominates a (b happened after a)
   *   0  if concurrent (neither dominates)
   * @param {Object} a
   * @param {Object} b
   * @returns {number}
   */
  function compare(a, b) {
    const allKeys = new Set([...Object.keys(a), ...Object.keys(b)]);
    let aGreater = false;
    let bGreater = false;

    for (const key of allKeys) {
      const va = a[key] || 0;
      const vb = b[key] || 0;
      if (va > vb) aGreater = true;
      if (vb > va) bGreater = true;
    }

    if (aGreater && !bGreater) return 1;
    if (bGreater && !aGreater) return -1;
    return 0; // concurrent
  }

  /**
   * Check if a vector clock dominates (happens-after) another.
   * @param {Object} a
   * @param {Object} b
   * @returns {boolean}
   */
  function dominates(a, b) {
    return compare(a, b) === 1;
  }

  /**
   * Get the current vector clock (copy).
   * @returns {Object}
   */
  function getClock() {
    return { ...vectorClock };
  }

  /**
   * Get the total "tick count" — sum of all counters.
   * Useful for ordering / debugging.
   * @returns {number}
   */
  function getTotalTicks() {
    return Object.values(vectorClock).reduce((sum, v) => sum + v, 0);
  }

  /**
   * Reset the clock (e.g., on room change).
   */
  function reset() {
    vectorClock = {};
    if (userId) vectorClock[userId] = 0;
  }

  return {
    init,
    increment,
    merge,
    compare,
    dominates,
    getClock,
    getTotalTicks,
    reset,
  };
})();
