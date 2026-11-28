"""Native Core review surfaces are independent of optional feature install."""
from pathlib import Path

NATIVE = Path(__file__).resolve().parents[1] / "native/Haven.Desktop"


def source(name):
    return (NATIVE / name).read_text(encoding="utf8")


def test_core_session_controls_are_not_gated_by_extension_catalog():
    memory = source("MainWindow.Memory.cs")
    sessions = source("MainWindow.Sessions.cs")
    optional = source("MainWindow.LocalWorkflows.cs")
    assert "EnsureCoreSessionControls();" in memory
    assert "MemoryPanel.Children.Insert(1, _coreSessionPanel)" in sessions
    assert "ReferenceEquals(_coreSessionClient, _client)" in sessions
    assert "section.Children.Add(SessionControls())" not in optional
    # Provider-neutral authorization and the existing pending command journal
    # are retained; moving UI does not change dispatch or session grants.
    assert "SessionPendingJournal.Read()" in sessions
    assert "new SessionClient(new LocalSessionTransport(_client!))" in sessions


def test_decision_context_is_direct_core_read_instead_of_inspector_feature():
    code = source("MainWindow.LocalWorkflows.cs")
    assert 'WorkflowButton("Inspect decision evidence"' in code
    assert 'LocalWorkflowAsync("decisions.context", new { decision_id = decisionRef, limit = 1 })' in code
    assert "No accepted decision evidence is currently visible." in code


def test_task_goal_review_displays_unknown_outcome_and_never_dispatches():
    code = source("MainWindow.Tasks.cs")
    method = code.split("private async Task RefreshGoalReviewAsync()", 1)[1].split("private async void", 1)[0]
    assert 'LocalWorkflowAsync("goals.list", new { })' in method
    assert "reconciliation_required" in method
    assert "completion is unknown" in method
    assert "goals.run.begin" not in method
    assert "goals.run.finish" not in method
    assert "goals.transition" not in method


def test_native_tour_requires_user_opt_in_and_can_skip():
    code = source("MainWindow.Today.cs")
    assert 'WorkflowButton("Take the optional tour", ShowOptionalTourAsync)' in code
    assert 'CloseButtonText = "Skip tour"' in code
    assert "if (result == ContentDialogResult.None) break;" in code
    assert "index += result == ContentDialogResult.Secondary ? -1 : 1;" in code
    assert "await ShowOptionalTourAsync();" not in code
