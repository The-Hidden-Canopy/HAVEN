# Native repair and acceptance continuation — 2026-12-02

Follow-up for the event-pipe and Windows path findings is recorded in
`shutdown-path-repair-20261202.md`.

This continues `quality-reconciliation-20261202.md` in the same isolated,
uncommitted worktree at `5b9bf66f5855f43a4bd6618d28fa28133918e3b5`.
The original checkout and its local changes were not reset or replaced.

## Repair ledger

1. **Owner requirement:** `native/Haven.Desktop/Setup/SetupWizardView.xaml.cs`
   now says a normal installation requires a named owner. The underlying
   owner gate remains unchanged; normal ownerless and member-only completion
   are rejected and explicit demo completion remains available.
2. **Actual storage:** `haven/web/setup_service.py` reports the active setup
   store directory rather than a saved or default path that may not be in
   use. The existing `default`/`chosen` response values remain compatible.
   Tests cover default, argument, environment precedence, a stale saved path,
   and moving to a selected directory.
3. **Task feedback:** `native/Haven.Desktop/MainWindow.Projects.cs`,
   `MainWindow.Tasks.cs`, `MainWindow.Navigation.cs`, and
   `Services/TaskQuickAdd.cs` distinguish acknowledged creation from
   refusal/uncertainty, preserve input on non-acknowledgement and concurrent
   edits, suppress overlapping quick-add requests, and retain feedback across
   event-driven page redraws. Existing Core mutation and domain-event paths
   are reused. Unit checks cover success, refusal, lost response and a newer
   edit. A focused source check and actual native run exercise redraw behavior.
4. **Session unavailability:** `haven/faults.py` preserves only bounded static
   session failure codes through the public IPC failure envelope;
   `native/Haven.Desktop/MainWindow.Sessions.cs` clears stale selections and
   places unavailable/unauthorized guidance beside the load control. Tests
   cover no grant, a granted provider, provider disappearance and recovery,
   revocation, and rejection of unrecognized private code text.

Regression files changed: `tests/test_web_setup.py`,
`tests/test_integrated_sessions.py`, `tests/test_fault_registry.py`,
`tests/test_native_repair_contracts.py`,
`native/Haven.Android/session_contract/dotnet-tests/Program.cs`, and the new
`tests/native_task_quick_add` executable test project. Screenshots under
`docs/qa/evidence/20261202` contain synthetic data only.

The XAML fixture in `tests/test_readonly_evidence.py` now prunes generated
build directories and checks actual source files; on Windows, the old glob
could also match a directory named `Microsoft.UI.Xaml`. This is a test-only
fixture correction.

## Evidence and limits

- Framework-dependent x64 native build: zero warnings and errors; this is not
  the self-contained installer build.
- The reviewed-source packaging preflight rejected this dirty worktree as
  expected. No installer was built from uncommitted or unreviewed source.
- The final native build completed onboarding with an isolated synthetic
  household. Storage showed the active explicit data directory. An undated
  task was acknowledged, the acknowledgement remained visible after an event
  refresh, and the task appeared under Someday. No-provider session loading
  displayed bounded guidance in the visible panel instead of an unexpected
  error dialog.
- Focused Core/IPC/event regression: 46 passed. The separately added owner,
  task refresh and session cases passed. The .NET session contract and
  task-acknowledgement executable checks passed.
- Marketplace, plugin, extension, model-integrity, backup and reviewed-artifact
  batch: 112 passed, 4 skipped because this host cannot create the required
  symlink/junction fixtures. These tests do not qualify a real installer or
  a live third-party integration.
- A separate event-pipe shutdown test repeatedly printed Windows fatal
  exception `0xc0000008` at `haven/ipc/named_pipe.py` during shutdown, even
  though pytest returned a passing result. `stop` and the serving thread both
  participate in handle teardown; the exact race is not established. Treat
  interruption/shutdown acceptance as open, not green.
- A full 2,285-test regression was started; record its final result separately.
  Its first isolated failure was a filesystem-action confirmation test: the
  same synthetic Windows path arrived with different letter casing in the
  resource locator and request, and `haven/web/computer_actions.py` rejected
  the request before execution using a case-sensitive string comparison. This
  is a separate fail-closed identity defect, not proof that confirmation ran.
  The same test passed with a short temporary path without that capitalization
  mismatch; this does not repair the defect.

No physical device, live provider, model or household record was authorized
or changed. No migrations, dataset, model training or promotion occurred.
Signing, clean Windows install/upgrade/rollback/removal, matched performance,
held-out native workflows and real-provider recovery remain release gates.

Capability progress is bounded to the four repaired behaviors and their
listed tests; dataset and training progress are unchanged, and promotion
remains blocked on the open acceptance failures and release gates.

The session IPC result now retains static refusal codes already used by the
shared desktop/Android session client; setup retains its existing two source
values. This is an additive observable IPC error change and needs downstream
compatibility coverage. No RegOS, IDA Training, hidden_canopy_bot or Ask IDA
files were changed; cross-repository runtime effects have not been independently
qualified in this continuation. Dataset/evaluation impacts are unassessed.

Rollback the four repairs by reverting the listed repair hunks and their new
tests while retaining the pre-existing overlay; or continue from the original
untouched checkout. Do not reset or clean either worktree. Rejected options
include removing the owner gate, treating missing sessions as an empty list,
retrying an uncertain mutation automatically, and reporting compilation as
release acceptance.
