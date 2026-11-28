# Ask IDA and Crew Observer (local feature modules)

These trusted bundled, read-only features use HAVEN's normal explicit stage/install/enable/run lifecycle. They are not Export Consumers, provider activation, live status integrations, inference engines, automated agents, or a replacement task coordinator.

The owner chooses a local `.json` artifact in the desktop picker. The existing local IPC carries only `parameters: {"artifact_b64": "..."}`; up to 384 KiB decoded UTF-8 JSON. The module never opens a filename or resolves a path, reads another application's databases, invokes a CLI, runs a shell, calls a network endpoint or persists the selected raw artifact. The only command is `inspect`. No input returns `unavailable / select_local_json_record`. Invalid JSON, unknown structures, duplicate keys, non-finite numbers and over-limit inputs refuse with generic diagnostics. The existing lifecycle grants, revalidates and revokes principal/scope access; owner-only operations are `ask_ida.inspect`, `crew_observer.inspect`.

## IDA_CLI-Public application metadata

Save the public `ida about --json` output and choose the file in Ask IDA Observer. It is a reported snapshot, not installed/live status: only exact schema, product, numeric version, interface and `not_checked` release state are accepted. No CLI is invoked and no update is checked.

## Ask IDA local model view

Accepts existing model catalog JSON (`ida model list --json`) or an existing status record (`ida status --json`, specifically `runtime.local_llm`). The user creates or obtains that file separately; HAVEN does not run either command. The view uses only recognized local-only source provider IDs, safely bounded model identifiers, reported boolean fields, weight bytes, and the top-level selection identity. Hosted rows are omitted even when selected. Missing/unknown fields are shown as unknown, not healthy. Local paths, model roots, tokenizer paths, settings, credentials, prompts, model outputs, free-text statuses and agent state are excluded. Selected local model identity may be unavailable or omitted. No model is loaded, configured, selected or invoked.

## Crew Observer

Accepts existing CREW task/subtask list/inspect JSON objects/arrays, consolidation inspect rows, or explicit copied canonical-build lease/check/consolidation-batch records. A JSON-RPC 2.0 result envelope may wrap those objects/arrays. The user must explicitly select existing records authorized for their own manual review; the plugin does not connect to Crew. Source contracts: `crew/tasklist/coordinator.py` describe_task/describe_subtask, `crew/tasklist/consolidation.py` inspect_consolidation and build check schema, `crew/tasklist/schema.py`. The report retains known engineering IDs and status, progress counts, source-claimed commit/batch information, lease generation/status/timestamps, and explicit canonical build pass/fail. It does not include free-text objectives, task dependencies, code/file paths, log/evidence references, agent identifiers, raw credentials, or lease tokens. A recorded ACTIVE lease is not proof of an active process or current authority. A recorded pass is not independently verified certification. Empty selected JSON does not prove an empty project.

Both observers accept no action, path, shell, URL, principal, scope or permission fields from the caller. Reports are capped to 128 visible rows, with counts for the selected file only; input is capped at 1,024 entries. No automatic refresh, discovery, dispatch, telemetry, export, network use, model evaluation or autonomous workflow. Every result explicitly sets `source=user_selected_json`, `live_connection=false`, `verified=false`.

## Composition root

`from haven.extensions.product_observers import product_observer_releases, product_observer_operations` and append those exact host-reviewed releases to the existing lifecycle, merge their operations into the existing service catalog and add both operations to the owner-only policy set. New releases: `haven.ask-ida@0.1.0`, `haven.crew-observer@0.1.0` (both `inspect`). Never expose these to paired/network transport by adding a new gateway grant. Native picker only, explicit owner-selected artifact; reject oversized contents before reading them. Source files are packaged as ordinary module code; there is no third-party install/import.
