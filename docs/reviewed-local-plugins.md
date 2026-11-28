# Reviewed local plugin registration

An explicitly trusted local composition root may supply a tuple of
`ReviewedLocalPlugin` declarations through its host's
`reviewed_local_plugins` attribute before LocalWorkflows construction.
Only the fixed read-only preview command and operation contracts are accepted.
No package discovery, request supplied plugin selection, arbitrary callbacks
from untrusted inputs, new transport grants or private implementation is
included. The executable callbacks must already have been reviewed in
their private distribution; this is not an isolation sandbox.

Invalid explicit selections are rejected atomically without losing bundled
features or falling back to older plugin registration. Existing explicit
private bindings remain unchanged when no selection is supplied.
Stage/install/enable and current owner/scope checks still govern invocation.
The new registration does not attach paired-device bindings or private
frontend routes. The host and plugin must independently enforce opt-in,
entitlement and current evidence before presenting readiness; no readiness
is execution authority, no scheduler or training action is added.
