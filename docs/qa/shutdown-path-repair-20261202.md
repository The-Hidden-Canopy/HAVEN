# Event shutdown and Windows path identity — 2026-12-02

This continues the uncommitted worktree based on
`5b9bf66f5855f43a4bd6618d28fa28133918e3b5`. The original checkout and
preserved local overlays remain untouched. The earlier native repair ledger
is `native-repair-20261202.md`.

## Repair ledger

- `haven/ipc/named_pipe.py` coordinates handle interruption and closure
  under the handle lock, leaves normal close ownership with the serving
  thread, claims a remaining handle only once if a worker does not exit,
  closes a handle created after stop, and continues reporting a worker as
  running if it did not exit. `haven/ipc/events_pipe.py` obtains and clears
  the current event handle under the write lock so a delayed callback cannot
  use a handle from a previous connection.
- `haven/web/computer_actions.py` retains exact-path behavior. On Windows a
  differently cased path is accepted only when its normalized lexical path,
  filesystem identity, and resolved entry name all agree. Missing identity
  evidence and distinct case-sensitive names fail closed. This check does not
  authorize a move: the existing role, scope, justification, confirmation,
  provider and audit paths remain in force. Confirmation rechecks current
  resource evidence and records a denial if it changed while awaiting human
  approval. After a verified move, the originally named resource is marked
  stale even if the request used a case variant of its locator.
- Regression changes are in `tests/test_ipc_named_pipe.py`,
  `tests/test_event_pipe.py`, and `tests/test_computer_actions_service.py`.
  They cover competing closes, a handle created after stop, a stuck worker,
  waiting for a client, stale callbacks, real shutdown/restart, a slow reader,
  case variants, absent identity evidence, and distinct case-sensitive entry
  names. They also cover a move's stale-source consequence and denial after
  identity or freshness changes during confirmation. The Windows-specific
  tests do not prove behavior on every filesystem.
- `tests/test_public_tree_paths.py` fixes a test fixture that rejected all
  `../../` links even when they remain inside the repository, and prunes
  generated build directories. The test still rejects paths that resolve
  outside the repository and local-machine paths.

## Evidence

- The earlier full sequential run, before these repairs, completed with
  2,255 passed, 14 failed and 16 skipped. It also emitted a Windows invalid
  handle diagnostic despite a passing pipe test. Its failures included the
  reproduced case mismatch, tests comparing raw path spelling, the internal
  documentation-link false positive, and one model-staging cleanup race.
- After repair, the named-pipe, event and computer-action batch passed 38
  tests with the ordinary sandbox temporary path and no fatal diagnostic.
  Eight additional focused race/identity cases, the real slow-reader case,
  the stop/restart case, and two waiting/stuck-worker cases passed. Some of
  these are repeated executions rather than distinct tests.
- The real event-pipe shutdown diagnostic check runs the scenario twice in a
  separate process with faulthandler enabled and requires clean stderr; the
  slow-reader case is also isolated and time-bounded.
- The final focused action, IPC and event batch passed 52 tests with the
  ordinary sandbox temporary path. An adversarial case-variant move initially
  exposed an incorrectly current source resource; the consequence fix and
  confirmation-time identity and stale-evidence denials passed in this batch.
- Four informal unconnected RPC-pipe stop observations were 78, 31, 31 and
  47 ms on this host. This small synthetic sample is not a startup or
  responsiveness benchmark and has no matched baseline.
- The completed regression covered all 225 `test_*.py` / `*_test.py` files
  under `tests`, split into three processes with separate short temporary
  roots and explicit checks that `haven` imports from this worktree. Results:
  758 passed / 9 skipped, 749 passed / 1 skipped, and 776 passed / 6 skipped;
  total **2,283 passed, 16 skipped, zero failed**. The skips cover optional
  model backends, opt-in audio hardware and unavailable symlink/junction
  privileges. The focused 52-test run is separate and overlaps this suite.
  An earlier shard attempt imported an installed package and was stopped;
  those partial results and the subsequent interrupted shards are discarded.

## Remaining boundaries

`DownloadJobManager` currently publishes `READY` before its staging cleanup in
`finally`; the staging-absence test failed once in the earlier full run and
passed on an isolated rerun. The follow-up repair and its limits are recorded
in `model-readiness-repair-20261202.md`.
Real-provider recovery, clean installer/upgrade/rollback/removal, signatures,
hardware, matched performance and release acceptance remain unqualified.
Symlink/junction tests require privileges unavailable on this host. A real
case-sensitive Windows directory was not available for these tests; the
distinct-entry adversarial case uses a controlled filesystem-identity stub.
Identity is rechecked at confirmation but is not pinned by an operating-system
handle through execution; a filesystem change in that remaining interval is
not ruled out by these tests.

No migrations, changes to physical devices, datasets, training or promotion
were performed. No state-transition, audit, authority or human-confirmation
boundary was removed. Cross-repository runtime effects have not been
independently qualified. Roll back by reverting only the listed repair and
test hunks, preserving the earlier local overlay; never reset or clean either
checkout. Rejected approaches were blindly lowercasing paths, treating a
missing path as an identity match, closing the same handle from both threads,
and treating pytest's exit status as proof when a fatal diagnostic was printed.
