# Download isolation, cleanup and awake indicator — 2026-12-02

Work continues in the uncommitted worktree based on
`5b9bf66f5855f43a4bd6618d28fa28133918e3b5`. The original checkout and its
preserved local changes remain untouched.

## Repair ledger

- `haven/models/download_lock.py` holds a nonblocking OS file lock per model
  ID across cooperating background managers and synchronous URL installs.
  The lock remains held through staging cleanup, is released before terminal
  job notification, and is released by the OS if the owning process dies.
  Lock files remain in the models root to avoid delete/recreate races; they
  contain no model data. Competing jobs report `model_download_in_progress`.
  Queued cancellation and the worker's start transition are coordinated so
  a cancelled job cannot re-enter downloading or touch its staging directory.
- `haven/models/jobs.py`, `haven/faults.py`, `haven/web/server.py` and the
  native Models page surface cleanup failures with bounded public codes and
  retain the original failure and cleanup exception in private job evidence.
  A successfully installed model stays ready in the registry even when its
  download job fails cleanup. A subsequent rejected duplicate does not reset
  that ready registry record. Cleanup failure is not represented as success.
- `haven/models/storage.py` normalizes equivalent Windows extended-length
  drive and UNC prefixes for the existing containment comparison. During
  concurrent creation this host returned an ordinary root and a `\\?\`
  child; the previous comparison raised a false different-drive error.
  The normal and escape-path tests remain in force.
- The native executable and window use an icon converted from HAVEN's existing
  mark. A read-only `voice.status` IPC response carries only the current voice
  enabled flag and state. The native in-window and floating mark are visible
  for observed awake/listening/interpreting/speaking states. One-second async
  polling does not overlap; it hides the indicator on disconnect, unavailable
  state or a response older than two seconds. This does not enable a microphone,
  create a voice provider, or authorize an action. Shorter transients may be
  missed between polls.

This continuation changed `haven/models/{download_lock,jobs,manager,storage}.py`,
`haven/faults.py`, `haven/web/server.py`,
`native/Haven.Desktop/{Haven.Desktop.csproj,MainWindow.Awake.cs,MainWindow.Models.cs,MainWindow.xaml,MainWindow.xaml.cs}`,
`native/Haven.Desktop/Services/{AwakeVoiceState,HavenCoreClient}.cs`, and the
two HAVEN mark assets under `native/Haven.Desktop/Assets`. Regression changes
are in `tests/{test_models_jobs,test_models_storage,test_web_models_jobs,test_ipc_system}.py`
and `tests/native_awake_indicator`. This ledger and its three synthetic
evidence images are also new. Existing changes from earlier work remain.

## Observations and tests

- Before repair, a deterministic duplicate-manager test observed the second
  install finish while the first was still active. A forced cleanup exception
  left a job nonterminal and raised an unhandled worker exception. A forced
  queued-cancellation interleaving also restarted the worker after cancellation;
  the regression verifies cancellation remains terminal and installation is
  never invoked.
- The prior interruption test was extended: a second manager in another
  process was rejected while a synthetic downloader held the lock, then a new
  manager resumed the actual partial file after that process was terminated.
- An isolated native demo client displayed the floating HAVEN mark and
  `HAVEN is listening` during a synthetic state and hid it after the state
  returned to dormant. The image is `evidence/20261202/awake-floating.jpg`.
  A second synthetic profile showed the same mark and listening label in the
  main window (`evidence/20261202/awake-in-window.jpg`). These are synthetic
  states, not a physical microphone or provider test.
- The first separate-output native launch failed at XAML resource loading:
  incremental build had omitted generated `.xbf` files from the new output
  directory. Copying the current build's generated `.xbf` resources into
  that disposable output allowed the client to launch. The subsequent source
  build passed; a release packaging build is still required.
- Eight repeated synthetic two-download queue runs passed after the Windows
  path comparison repair. The six focused overlap, queued-cancellation,
  cleanup-failure and extended-path cases passed after the cancellation fix.
- A 106-test model, storage, IPC, HTTP and fault run passed before the final
  queued-cancellation fix. The same final-code group then passed **107 tests**
  in 294.67 seconds, with no skips. These runs overlap. The
  previous full 2,283-passed / 16-skipped run predates this work. Attempts
  to repeat the full suite were interrupted by an execution-service restart
  and subsequently stopped under severe host load; no partial result is
  counted as a full-suite pass.
- The framework-dependent x64 native build completed with zero warnings and
  errors. The linked native awake-state executable check passed for enabled,
  disabled, dormant and unknown state boundaries.
- The extracted icon resource in the built executable contains the HAVEN mark;
  the desktop taskbar itself was not independently inspected.

## Boundaries and rollback

The lock is cooperative: unrelated code that bypasses both URL download entry
points, such as another program writing directly into the models directory,
is not excluded. It is scoped per model and does not serialize independent
manager instances updating the shared model registry for different IDs; that
cross-manager persistence boundary remains unqualified. The persistent lock
is not an authorization grant. Voice
polling uses the existing authenticated native channel and can miss brief
states; an unavailable or stalled response is not shown as listening. The
Windows taskbar rendering, real microphone, real provider recovery, clean
installer/upgrade/rollback/removal, signing, and matched performance remain
unqualified. No household records, private models, or physical devices were
used. No migration, training, dataset or promotion was performed.

Revert the listed download, fault, IPC and native indicator hunks and their
new tests/assets while retaining all earlier overlay changes; do not reset or
clean either checkout. Rejected alternatives were deleting a lock file on
release, silently claiming cleanup success, exposing raw filesystem errors,
lowercasing paths without containment checks, and fabricating microphone state.
