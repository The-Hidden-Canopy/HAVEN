# Bundled local artifact inspectors

Open Extensions in the desktop app. Stage, install and enable the trusted
bundled release, then select Inspect to choose an artifact. Inspection runs
on the local HAVEN host and returns only a bounded structured view. The
selected bytes are not stored as memories, sent to product runtimes or
recorded in lifecycle receipts. The selected path is never passed to the
host. An inspection is not a connection to a running product or an
authorization to execute a project.

After enabling an inspector, the related HAVEN page can open it directly:
Tasks offers Crew, BuildThread and BUNDLE; Projects offers STRATA and Creator;
Models offers Ask IDA, Neural Foundry and NeuroWeave. Select a record from
that page to display its bounded report beside the existing workflow. This
does not import source data into HAVEN or establish live state.

| Inspector | Choose |
|---|---|
| BUNDLE | Saved BUNDLE snapshot JSON |
| BuildThread | Saved projection and branches JSON |
| STRATA | Project manifest.json, scene.json, citations.json, or provenance.json |
| Creator | .carto, .carto-prepared, or .vanta.json |
| Neural Foundry | One to four supported JSON model/data/checkpoint records |
| NeuroWeave Inspector | One to four supported JSON graph/package/experiment records |
| Ask IDA Observer | Saved public `ida about --json` metadata or local model inventory/status JSON |
| Crew Observer | Saved task, subtask or consolidation JSON |

STRATA citations and provenance are separately inspected metadata snapshots; the inspector reports counts, digest presence and no historical truth or cross-file integrity verification. It does not follow source URLs, tool references or paths.

Select one file except for the two research inspectors, which accept up to
four. The desktop limits each selection, in total, to 384 KiB, including a
multi-file selection. An oversize selection is refused, not truncated. If
a combined research selection exceeds this limit, inspect smaller supported
records separately. Cancellation makes no inspection request. The host
validates the supported formats and rejects invalid or unrecognized input.
The result represents the supplied records, not current product state or
a verified execution. The owner and current active scope are required for
activation and inspection. Third-party plug-in loading remains blocked by
the existing isolation policy. These inspectors neither add a network
integration nor change the paired-device gateway.
