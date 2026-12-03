# Today and Needs You partial availability — integration handoff

Needs You now returns the observed items and count with `complete` and a
bounded list of unavailable source labels. Failed sources no longer silently
become a complete empty list. Home and computer confirmation sources are
collected separately so one failure does not erase the other; malformed
individual confirmation and credential records are skipped while the affected
source is marked incomplete. Error details and credentials are not included in
the availability labels. Existing source adapters that implement only
`collect` remain supported.

Today carries incomplete status for unavailable or unconfigured calendar
evidence and failed authority/model reads while preserving other available
items. Malformed calendar events and naive event timestamps are not presented
as observed facts. Today and Needs You reject a naive projection clock.
The native Today and Needs You views display partial counts as lower bounds,
show a warning instead of an empty-success message, and hide prior Today
content on a failed whole-snapshot request. Disabled window observation is
marked incomplete for the activity region; stored stale file observations are
labeled as stale. A snapshot's error list names regions, not provider secrets.
Blocked-task summaries no longer expose dependency titles from scopes the
current identity cannot see; missing or hidden dependency details are stated
as unavailable instead of treated as resolved.

## Change ledger

- **Files:** `haven/attention/service.py`,
  `haven/attention/sources/authority.py`, `haven/attention/sources/providers.py`,
  `haven/attention/sources/tasks.py`,
  `haven/today/service.py`, `haven/web/server.py`,
  `native/Haven.Desktop/MainWindow.Today.cs`, `tests/test_attention_service.py`,
  `tests/test_attention_sources.py`, `tests/test_attention_provider_source.py`,
  `tests/test_needs_you_ipc.py`, `tests/test_today_cards.py`, `TASKS.md`, and
  this note.
- **Capability gained:** available attention and deadline evidence can remain
  visible when another source fails, without a complete-empty claim.
- **Boundary improved:** source failures, invalid evidence, unconfigured
  calendar/activity sources, and missing completeness flags do not become a
  confirmed empty native view; partial counts are labeled as lower bounds.
  Task dependency labels are restricted to visible scopes.
- **Governance preserved:** no action, approval, scope or provider authority is
  granted. Existing domain transitions, audit paths and human confirmation
  boundaries remain unchanged. Existing calendar observation may update its
  resource projection; this change adds no new write path.
- **Tests added/updated:** checks for partial attention and calendar failures,
  healthy configured-calendar projection, malformed authority and credential
  records, hidden task-dependency details, and the additive IPC response shape.
- **Tests run:** the selected attention service/source, Needs You IPC, Today
  cards, and native repair-contract suites passed with the two model-download
  loopback tests excluded. Earlier runs exposed four obsolete response-shape
  expectations, which were updated. Those earlier runs included existing
  failed-download tests that attempted a connection to `127.0.0.1:1`; no real
  remote provider was exercised.
- **Build:** one `dotnet build` of the native desktop project with
  `--no-restore`, x64 and a separate `bin-integration` output succeeded with
  zero warnings and errors.
- **Not run:** interactive native proof, real credentials, provider outage,
  hardware, signing, and release acceptance.
- **Risks:** new additive response fields
  require compatible native handling; older clients may still display an
  incomplete count as complete. Unconfigured calendars intentionally report
  incomplete, so the UI may show warnings in a local-only installation.
  Source adapters that swallow their own failures outside the changed paths
  can still hide unavailable evidence. A valid source may change after the
  snapshot, and the view is not a live guarantee.
- **Rollback:** reverse these specific availability fields, source handling,
  native presentation and task/handoff notes while preserving pre-existing
  worktree edits. No database migration or durable data rewrite is introduced.
- **Rejected:** presenting provider failure as an empty result, hiding healthy
  evidence because a separate source failed, emitting raw provider exception
  text, and fabricating a current or complete count.
- **Follow-up:** verify healthy, partial and total failures, malformed records,
  scope boundaries, stale and naive timestamps, missing flags from older Core,
  empty versus unconfigured sources, native reconnect, and confirmation
  preservation with real providers. Complete the native proof loop separately.
- **Cross-product impact:** HAVEN source and native UI only; RegOS, IDA
  Training, hidden_canopy_bot and Ask_IDA contracts and datasets are unchanged.
