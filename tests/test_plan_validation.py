from haven.core.consequence import ConsequenceClass
from haven.plans import AssistantPlan, PlanStatus, PlanStep, RequestedOperation, PlanValidationError, validate_plan


SCOPE = "scope:visible"


def _step(*, step_id="step:one", capability="task.create", target_ref=None, revision=None, depends_on=()):
    operation = RequestedOperation(
        domain="tasks",
        capability=capability,
        target_ref=target_ref,
        scope_id=SCOPE,
        consequence_class=ConsequenceClass.REVERSIBLE_LOCAL,
        target_revision=revision,
    )
    return PlanStep(
        step_id=step_id,
        kind="propose_task",
        domain="tasks",
        target_ref=target_ref,
        source_refs=("task:source",),
        depends_on=depends_on,
        scope_id=SCOPE,
        consequence_class=ConsequenceClass.REVERSIBLE_LOCAL,
        estimated_consequence="creates one reviewable task",
        requested_operation=operation,
    )


def _plan(*steps):
    return AssistantPlan(
        plan_id="plan:one",
        goal_id=None,
        principal_id="principal:owner",
        objective="finish the proposal",
        context_snapshot_ref="context:one",
        steps=tuple(steps),
        status=PlanStatus.NEEDS_REVIEW,
    )


def test_valid_plan_is_only_a_reviewable_value():
    plan = _plan(_step())
    validate_plan(plan, visible_scope_ids=(SCOPE,))
    assert plan.status is PlanStatus.NEEDS_REVIEW


def test_model_cannot_request_arbitrary_shell_or_unknown_capability():
    step = _step(capability="execute_shell")
    try:
        validate_plan(_plan(step), visible_scope_ids=(SCOPE,))
    except PlanValidationError as exc:
        assert exc.code == "unsupported_capability"
    else:
        raise AssertionError("unsupported capability was accepted")


def test_hidden_scope_is_rejected_even_when_the_plan_is_well_formed():
    hidden = _step()
    hidden = PlanStep(
        **{**hidden.__dict__, "scope_id": "scope:hidden", "requested_operation": RequestedOperation(
            domain="tasks",
            capability="task.create",
            target_ref=None,
            scope_id="scope:hidden",
            consequence_class=ConsequenceClass.REVERSIBLE_LOCAL,
        )}
    )
    try:
        validate_plan(_plan(hidden), visible_scope_ids=(SCOPE,))
    except PlanValidationError as exc:
        assert exc.code == "out_of_scope"
    else:
        raise AssertionError("hidden scope was accepted")


def test_cycle_is_rejected_before_any_dispatch_layer_exists():
    first = _step(step_id="step:one", depends_on=("step:two",))
    second = _step(step_id="step:two", depends_on=("step:one",))
    try:
        validate_plan(_plan(first, second), visible_scope_ids=(SCOPE,))
    except PlanValidationError as exc:
        assert exc.code == "dependency_cycle"
    else:
        raise AssertionError("cycle was accepted")


def test_revision_bound_mutation_requires_current_target_revision():
    step = _step(capability="task.complete", target_ref="task:target", revision=2)
    try:
        validate_plan(_plan(step), visible_scope_ids=(SCOPE,), current_revisions={"task:target": 3})
    except PlanValidationError as exc:
        assert exc.code == "stale_revision"
    else:
        raise AssertionError("stale target was accepted")


def test_revision_bound_mutation_without_revision_is_rejected():
    step = _step(capability="task.complete", target_ref="task:target")
    try:
        validate_plan(_plan(step), visible_scope_ids=(SCOPE,))
    except PlanValidationError as exc:
        assert exc.code == "missing_target_revision"
    else:
        raise AssertionError("unversioned mutation was accepted")


def test_missing_evidence_is_rejected_for_action_steps():
    step = _step()
    step = PlanStep(**{**step.__dict__, "source_refs": ()})
    try:
        validate_plan(_plan(step), visible_scope_ids=(SCOPE,))
    except PlanValidationError as exc:
        assert exc.code == "missing_evidence"
    else:
        raise AssertionError("action without evidence was accepted")
