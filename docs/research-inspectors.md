# Neural Foundry and NeuroWeave Inspector local features

These are host-reviewed, read-only Feature Modules under HAVEN's existing
[feature module lifecycle](feature-modules.md), not Hub Export Consumers or
an extension of the signed plugin catalog. They are explicitly installed and
enabled, then invoked by a local owner choosing files in the native UI. They
do not launch Foundry or NeuroWeave, attach inference or training providers,
resolve referenced paths, load models, mutate weights, install packages,
contact the network, or send an export.

## Host integration

The composition root imports `research_inspector_releases()` and
`research_inspector_operations()` from
`haven.extensions.research_inspectors`. Both releases have version 0.1.0:

| Feature ID | Capability | Command |
|---|---|---|
| `haven.neural-foundry` | `neural_foundry.inspect` | `inspect` |
| `haven.neuroweave-inspector` | `neuroweave_inspector.inspect` | `inspect` |

The host authorizes these exact operations under the existing owner and scope
membership rules. Neither capability belongs to paired-device grants, agent
invocation, or Export Consumer scopes. The module itself has no filesystem
reader or external endpoint. The native host selects only explicitly picked
JSON files, including `graph.nwir.json`, reads a bounded number of bytes, and
passes content through the IPC service:

```json
{
  "action": "run",
  "feature_id": "haven.neural-foundry",
  "command": "inspect",
  "parameters": {
    "documents": [{"content_b64": "<base64-encoded selected UTF-8 JSON bytes>"}]
  }
}
```

The host permits 1--4 documents, maximum 512 KiB decoded aggregate. Base64
keeps the input below HAVEN's 1 MiB frame limit regardless of JSON escaping.
The native picker may apply a smaller cap. No filename, path, URL, credential,
scope override, or executable command is accepted. Empty selection reports
`source_unavailable`; unknown format reports `document_unsupported`; malformed,
duplicate-key, nonfinite, oversized or over-record-limit input reports
`document_invalid`. Error text excludes selected content. The lifecycle
continues to revalidate owner scope before/after execution, and invalidates
retained service handles on revoke, disable, close and updates.

No input or output is persisted by the inspector; lifecycle state contains only
installation metadata. Results are local, bounded numeric/boolean/category
projections, plus SHA-256 of the exact selected documents. Unknown field
values are discarded; known categories not in the closed vocabulary become
`other`. In particular, no raw private identifiers, paths, token strings,
checkpoint payloads, training commands, free text, or graph node IDs are
echoed. These selected document hashes and reports remain subject to HAVEN's
local-only privacy boundary; they are not sharing authorization.

## Neural Foundry

Supported existing source contracts, with truthful evidence status:

- `canopy-foundry-execution-plan.v1`: declared model dimensions/precision roles,
  device/capability counts, and planner acceptance/runtime verification flags.
  A plan is not an executed run.
- `canopy-foundry-execution-receipt.v1`: requested/resolved/accepted/observed/
  persisted states, evidence-tier declaration, checkpoint declarations,
  presence of binding digests, and bounded observed counters. Inconsistent
  chains or an explicit unobserved state suppress observed metrics.
- `neural-forge-worker-manifest.v2`: declaration of policy limits and presence
  of referenced model/dataset/checkpoint/lineage IDs without resolving them.
- Native model manifest (`native_model_manifest.json`): declared dimensions,
  tensor count, weight bytes, dtype and optional resumability/model flags.
- Native checkpoint manifest (`native_checkpoint_manifest.json`): declared global
  step and promotion flag, not checkpoint validation.
- Native input manifest (`native_input_manifest.json`): only whether dataset
  and tokenizer path declarations exist, no resolved locations or data access.

Same-kind selected documents have numeric field differences. No comparison
implies the same dataset, device, run, configuration, metrics definition, or
evidence tier; the output explicitly marks comparability unverified.

## NeuroWeave Inspector

- NWIR 1.0 typed graph: counts of nodes, edges, operators, regions, ports,
  parameter/state groups, learning rules, extensions, delayed edges and
  declared parameter elements. Categories describe known node type, edge
  mechanism and port direction. Checks summarize duplicate identities and
  unresolved node/operator/port/region references. This is not a comprehensive
  graph validator or runtime acceptance.
- NWBrain format version 1 manifest: declared graph and parameter revision,
  source classification, and digest presence. Selecting a graph and a
  manifest together computes the canonical graph digest from selected JSON
  (UTF-8, sorted keys, compact separators) and compares it with the manifest;
  brain identity and graph revision match are local booleans. This does not
  verify parameters, state, lineage, extensions or full package integrity.
- `marmoset-interaction-experiment-result-v1`: selected report rows,
  declared accuracy/held-out/forgetting outcomes and resource measurements;
  arm-level averages and same-labeled-arm mean differences across reports,
  without treating null resource measurements as zero. No claim of statistical
  significance, equal budgets or matched populations.
- Local training-check report with the native documented shape: declared
  microsteps, optimizer updates, finite/parity flags, counters, configuration
  counts, elapsed time and resource measurement. No training is started.

All experiment metrics are declarations in selected files, not automatically
verified against runtime or reproduced. Nothing in the dashboard is an
authority token, a training recommendation, or a deployment approval.

## Tests and limits

Run the focused suite using `python -m pytest tests/test_research_inspectors.py`.
Synthetic fixtures cover lifecycle installation/enable/disable/revoke, foreign
scope, unknown commands, missing source, malformed JSON and private fields,
typed graph summaries, canonical selected digest linkage, numeric comparisons,
and native IPC frame bounds. Actual local documents can be supplied via the
native picker without modifying this repository. Larger graph packages require
a future reviewed streaming/file-owner boundary; this feature will reject them
rather than weaken the IPC or parse bounds.
