# HAVEN quality reconciliation — 2026-12-02

This is an interim engineering record, not native or release acceptance.
The isolated worktree starts from locally fetched commit
`5b9bf66f5855f43a4bd6618d28fa28133918e3b5`; no remote fetch was made. The
original checkout remains at `6e724861f5cc2dafa7dfa4b8b0d9ce2289755004`
with its preserved local work. Its tracked diff was applied to the worktree;
untracked source and documentation were compared with the incoming commit.
Generated `bin-integration` output was left in the original checkout, not
treated as source. No reconciliation commit has been made.

Compared with the worktree base, the tracked local overlay affects `README.md`,
`docs/marketplace.md`, `docs/reviewed-artifacts.md`,
`haven/marketplace/{__init__.py,contracts.py,starter_catalog.json}`,
`haven/today/service.py`, `haven/web/{marketplace_api.py,server.py}`,
`native/Haven.Desktop/{MainWindow.Composer.cs,MainWindow.Marketplace.cs,MainWindow.Navigation.cs,MainWindow.Today.cs,MainWindow.xaml,MainWindow.xaml.cs}`,
and `tests/{test_attention_sources.py,test_marketplace_catalog.py,test_needs_you_ipc.py,test_reviewed_artifact_core.py,test_today_cards.py,test_web_marketplace.py}`.
The new composition regression is in `tests/test_reviewed_artifact_core.py`;
the reviewed-artifact documentation also combines the local shortcut notes
with the incoming format additions.

Copied untracked local work comprises `docs/app-update-notice.md`,
`docs/qa/today-partial-availability-20261126.md`, the two Latch screenshots
under `docs/screenshots`, `native/Haven.Desktop/MainWindow.ReviewedArtifactShortcuts.cs`,
`native/Haven.Desktop/MainWindow.Updates.cs`,
`native/Haven.Desktop/Services/AppUpdateStatus.cs`,
`tests/app_update_contract_tests.cs`, and `tests/test_app_update_source.py`.
This QA record is new as well. Existing local files already identical to the
incoming revision need no overlay in this worktree.

The three overlapping tracked files were reconciled by retaining stricter
local partial-evidence validation in Today and retaining the incoming
host-reviewed local-plugin registration boundary. The incoming STRATA
citations/provenance and public IDA CLI metadata inspectors remain present;
local navigation shortcuts were retained. A composition regression checks
that the eight inspectors coexist with a reviewed plugin and that malformed
plugin selection does not activate a private broker.

## Evidence

- Focused Python run: 136 passed, one backup test failed at the sandbox's
  long temporary path (`WinError 206`). That test passed on rerun using a
  short disposable path. This does not prove long-path support.
- Additional inspector IPC, backup, routing and packaging-contract run:
  42 passed, 3 skipped due to unavailable symlink privilege.
- Synthetic camera actuation, automation lifecycle, conversation provider,
  external agent actions and evidence confidence run: 42 passed.
- New composition regression: 1 passed. The eight-inspector IPC test exercises
  stage/install/enable/inspect/disable/uninstall, rejected scope and receipt
  privacy using synthetic selected artifacts. It does not prove a live
  connection to any of those products.
- A framework-dependent native build using locally cached dependencies
  succeeded with zero warnings. It is not a self-contained distribution build.
- The reconciled framework-dependent native client and Core were launched
  with a disposable profile, model directory and data directory. The setup
  wizard was navigated through all seven steps; it rejected completion
  without an owner, then accepted a synthetic owner. A synthetic project was
  created and displayed. An undated synthetic task was created and found in
  Someday. Today displayed incomplete-source warnings; Memory and Models
  opened. These are limited observations, not complete workflow acceptance.
- The current executable also survived a five-second isolated XAML-only
  startup with Core intentionally absent. Screens were inspected during the
  interactive run, but no screenshots were saved as review artifacts.
- An older preserved native executable survived a five-second isolated XAML
  process startup with Core absent. Its exact source revision is not proven;
  it is not evidence for the reconciled source or an interactive workflow.
- The available `downloads/windows/HAVENSetup.exe` is unsigned, records
  application source `cbb669125ff49fdcb417be6744805f6a0ef8f962`, and its
  SHA-256 matches `4e044bfa1ac177a2f382b0e3d411371620c20b3619a0d18230ea514865984577`.

## Observed native defects

1. Welcome says an owner is needed once a real provider is connected, but a
   fresh normal installation with all providers skipped refused setup
   completion without an owner. The normal boot persists a household identity
   and `finish` enforces the owner boundary. Keep that authority gate; align
   the welcome copy and its tests with the actual normal-install requirement.
2. With explicit `--data-dir` and `HAVEN_DATA_DIR`, the storage step displayed
   the profile's default `.haven` path while the real databases were created
   under the explicit data directory. The displayed location must derive from
   the host's actual active data directory. Test default, environment and CLI
   overrides as well as a moved directory, without changing existing data.
3. On Today-filtered Tasks, fast-adding an undated task cleared the input and
   left the empty message visible; the task existed under Someday. Provide an
   honest success indication and destination, and test successful, rejected
   and failed writes without discarding the user's input on failure.
4. With no shared-session provider, Load authorized sessions produced a
   generic unexpected-error dialog. The private synthetic-run diagnostic
   recorded `session_unavailable_or_denied`; handle this as unavailable or
   denied without implying an empty successful result. Test provider absence,
   denial, recovery and authorized sessions.

The items above were observed or traced; no production repair is claimed.

## Remaining gates and boundaries

No clean Windows installation, complete first-run acceptance, upgrade, rollback, offline
removal, signed catalog acceptance, real-provider integration, event-channel
interruption, current-source screenshot, matched performance measurement, or
full regression/held-out qualification was completed here. No physical device
was authorized or changed. No dataset, model training, promotion, or release
claim follows from these checks. Windows backup behavior at long paths remains
unqualified. The current source and copied local additions are uncommitted and
require review before packaging; the reviewed-source build gate rejects dirty
application inputs.

Rollback is to continue using the untouched original checkout and disregard
the separate worktree and saved tracked-diff patch. Do not discard preserved
local or generated files as part of rollback.
