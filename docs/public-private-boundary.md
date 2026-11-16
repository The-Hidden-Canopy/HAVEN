# HAVEN public/private boundary

This boundary is a release gate, not a suggestion. HAVEN must not be
published, uploaded, pushed, or connected to an external relay with household
data unless the owner has explicitly approved the exact export and destination.

## Public by default

These may be distributed with the open project when they contain no local
machine data:

- source code, tests, schemas, contracts, and build instructions;
- documentation and synthetic/demo fixtures;
- signed marketplace/plugin metadata that passes the catalog boundary and
  contains no household data;
- an explicitly selected, versioned, redacted diagnostic or receipt export
  after its destination and audience are shown to the owner.

## Private by default

These stay on the installation and must not appear in logs, catalog metadata,
portable handoffs, support-diagnostic exports, issue reports, or release
artifacts:

- names, principal IDs, household IDs, scope IDs, people, rooms, tasks,
  projects, claims, conversation content, and raw evidence;
- filesystem paths, browser URLs/tabs, account addresses, provider endpoints,
  installation IDs, machine identifiers, and model-local paths;
- raw receipts, action parameters, confirmation material, credentials, tokens,
  passwords, credential references, DPAPI ciphertext, private keys, and model
  weights;
- unreviewed logs, crash dumps, database files, backup directories, and
  provider configuration sidecars.

### Owner-designated private material

Sensitivity does not depend only on whether data describes a household. The
following are private whenever they are supplied or labeled that way by the
owner, even if they contain no household record:

- unpublished strategy, internal roadmaps, docuseries packages, private
  appendices, and release-planning notes;
- adjacent-repository names, internal architecture details, operational
  findings, and deployment information;
- conversation content, agent transcripts, task attachments, temporary work,
  and uncommitted diffs;
- any file, message, or artifact whose audience the owner has not explicitly
  widened.

Being present in a working checkout, an attachment, a test fixture, or a
conversation does not make material public. An agent must not infer public status
from availability; public status must be an explicit owner decision.

“Redacted” means an allowlisted projection has removed those fields; it does
not mean that a raw database or raw JSON export is safe to attach. Portable
handoffs are bounded context, not a sharing shortcut, and do not grant the
recipient authority.

## Release rule

No release claim is valid until all of the following are true:

1. the public/private boundary is reviewed by the owner;
2. the exact files, audience, and destination are named;
3. secret and household-data tests pass against the proposed artifact;
4. live-provider, hardware, interactive UI, and packaging gates are either
   verified or clearly marked blocked;
5. the owner explicitly approves the release action.

Until that happens, work in this checkout remains local, uncommitted, and
unpublished. HAVEN does not use telemetry or a hidden upload path to turn
local work into a release.

## Model and kernel boundary

Model weights, CUDA/OpenVINO kernels, tokenizer files, adapters, checkpoints,
source paths, and runtime details are local intellectual property. The HAVEN
model manager may record an external endpoint as metadata, but the reference
runtime refuses to load any non-loopback inference endpoint. Only a literal
loopback address may receive an inference request. Requests containing raw
artifact fields or binary model material are rejected before serialization.

This is deliberately stricter than trusting a manifest's label or a model's
`PUBLIC` projection field. A future remote inference path needs a separately
approved, allowlisted redaction contract; it cannot be enabled by registering
an endpoint or by changing model metadata.
