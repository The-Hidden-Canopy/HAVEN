from pathlib import Path
import pytest
from haven.extensions.lifecycle import BundledFeatureRelease
from haven.extensions.reviewed_local_plugins import ReviewedLocalPlugin, add_reviewed_local_plugins

def callback(**kwargs): return {"state":"unavailable"}
def ghost(commands=("catalog","validate")):
    release = BundledFeatureRelease("haven.ghost-teacher","0.1.0","Ghost",lambda: object(),
                                    ("ghost_teacher.command",),commands)
    return ReviewedLocalPlugin(release, {"ghost_teacher.command":callback})

def test_explicit_registration_only():
    assert add_reviewed_local_plugins((),{},()) == ((),{})
    releases, operations = add_reviewed_local_plugins((),{},(ghost(),))
    assert len(releases)==1 and operations["ghost_teacher.command"] is callback

@pytest.mark.parametrize("selection",[None, [], ("ghost_teacher",), (ghost(("start",)),), (ghost(),ghost())])
def test_reject_unreviewed_selection(selection):
    with pytest.raises(ValueError): add_reviewed_local_plugins((),{},selection)

def test_no_operation_override():
    original={"ghost_teacher.command":callback}
    with pytest.raises(ValueError): add_reviewed_local_plugins((),original,(ghost(),))
    assert original == {"ghost_teacher.command":callback}

def test_traceglass_read_only_subset():
    release=BundledFeatureRelease("traceglass","0.1.0","TraceGlass",lambda:object(),
                                  ("traceglass.inspect","traceglass.verify_package"),("inspect","verify_package"))
    assert len(add_reviewed_local_plugins((),{},(ReviewedLocalPlugin(release,{k:callback for k in release.operations}),))[0])==1

def test_composition_is_host_only():
    s=(Path(__file__).parents[1]/"haven/web/local_workflows.py").read_text()
    assert 'getattr(host, "reviewed_local_plugins", ())' in s
    assert 'add_reviewed_local_plugins(releases, operations, selected)' in s
    assert 'mutations.add("ghost_teacher.command")' in s

def test_selected_preview_runs_only_after_explicit_lifecycle(tmp_path):
    from haven.extensions.lifecycle import FeatureContext, FeatureLifecycle, FeatureLifecycleError
    class Preview:
        def attach(self, *, services): self.services=services
        def detach(self): self.services=None
        def health(self): return self.services is not None
        def run(self, command, **parameters):
            if parameters: raise ValueError("unexpected parameter")
            return self.services.call("ghost_teacher.command", command=command)
    calls=[]
    def run(**kwargs):
        calls.append(kwargs)
        return {"state":"eligible_for_local_review", "execution_authorized":False, "training_started":False}
    release=BundledFeatureRelease("haven.ghost-teacher","0.1.0","Ghost",Preview,("ghost_teacher.command",),("catalog","validate"))
    releases,ops=add_reviewed_local_plugins((),{},(ReviewedLocalPlugin(release,{"ghost_teacher.command":run}),))
    context=FeatureContext("owner","scope")
    allowed={"yes":True}
    manager=FeatureLifecycle(tmp_path/"features.json",releases=releases,service_operations=ops,
        authorize=lambda principal,scope,op: allowed["yes"] and (principal,scope)==("owner","scope"))
    manager.stage(release.feature_id,release.version,context=context)
    manager.install(release.feature_id,context=context)
    assert not calls
    manager.enable(release.feature_id,context=context)
    assert not calls
    result=manager.run(release.feature_id,"validate",context=context)
    assert result["result"]["execution_authorized"] is False
    assert calls==[{"principal_id":"owner","scope_id":"scope","command":"validate"}]
    with pytest.raises(FeatureLifecycleError):
        manager.run(release.feature_id,"start",context=context)
    allowed["yes"]=False
    with pytest.raises(FeatureLifecycleError):
        manager.run(release.feature_id,"validate",context=context)
    assert len(calls)==1
    manager.close()
