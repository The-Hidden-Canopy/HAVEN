# Model-download readiness follow-up — 2026-12-02

This continues the uncommitted isolated worktree at
`5b9bf66f5855f43a4bd6618d28fa28133918e3b5`. The original checkout and
preserved local overlay remain untouched.

## Repair and governance

`haven/models/jobs.py` now determines the outcome of an active download,
performs the existing best-effort staging cleanup, then publishes the terminal
job state and subscriber callback. This applies to success, failed installs,
and in-flight cancellation. It does not change the verified model registry
transition, queued-job cancellation, the two-download concurrency limit, or
the resumable per-model staging location. A verified model record can become
ready while the download job is still completing cleanup; those are distinct
states.

The pre-existing cleanup policy ignores removal errors. Consequently this
change establishes that the cleanup attempt has returned before terminal
publication, not that every file was removed when the filesystem refuses it.
The manager also uses a shared staging directory per manifest ID; overlapping
jobs for the same ID had not been qualified in this run. The follow-up repair
is recorded in `download-isolation-awake-20261202.md`. Cancellation is
cooperative and is not a guarantee that an installation already past its
download cancellation checks will be undone.

The repair does not add device authority, change human approval, add a model
promotion, or change the existing model registry and job-notification paths.
No migration, dataset change, training or promotion was performed.

## Evidence

- A deterministic barrier test in `tests/test_models_jobs.py` stopped
  cleanup for a synthetic local HTTP download. Before the repair all three
  cases failed: READY, FAILED and CANCELLED were observable while cleanup was
  blocked. After repair the cases check both job snapshots and subscriber
  callbacks, and verify the successful installed file and failure detail.
- A separate test terminates its own synthetic downloader process after bytes
  are present in a `.part` file, starts a fresh manager, observes a `206` Range
  response at the actual saved offset, and checks the installed bytes, model
  state and staging removal. This is a bounded interruption test, not proof
  of recovery from interruption during every registry or filesystem write.
- `tests/test_web_models_jobs.py` uses the real loopback HTTP interface with
  cleanup blocked and verifies that its job remains `verifying` until cleanup
  finishes. It does not exercise the Windows desktop UI.
- The download-job file passed 15 tests after the ordering repair; this run
  preceded the separate interruption test. The interruption test passed on
  its own. A wider model, IPC, web and provider run passed 342 tests and
  skipped three optional backend cases. The new HTTP cleanup test, added
  after that run had collected tests, passed separately. These runs overlap.
- `git diff --check` was clean apart from Git's existing line-ending notices.
- The previous complete regression is recorded in
  `shutdown-path-repair-20261202.md`; its 2,283 passed and 16 skipped are
  prior to this change; the full repository suite was not repeated here.

## Remaining acceptance and rollback

Clean Windows install, signed distribution, upgrades, rollback/removal,
real-provider recovery, hardware and matched performance remain unqualified;
the available installer is unsigned and built from an older revision. No
household records, private model or physical device were used. Roll back by
reverting the `haven/models/jobs.py` outcome/cleanup ordering hunk and the
new tests in `tests/test_models_jobs.py` and `tests/test_web_models_jobs.py`;
retain the existing local overlay and do not reset either checkout. Rejected
options include publishing READY early, discarding resumable partial files,
and equating a synthetic interface test with native or distribution acceptance.
