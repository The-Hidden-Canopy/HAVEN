# Local BUNDLE and BuildThread Feature Modules

HAVEN treats these as local **Feature Modules**, not Hub Export Consumers.
They receive one explicit user-selected JSON file through `inspect` and a
host-reviewed application-service operation. The feature never has a path
or database connection, invokes an executable, creates a purchase, transmits
data, or mutates the source product. A missing file is unavailable, not a
demo or a fabricated result.

## BUNDLE

Select one small JSON snapshot produced by the native read-only BUNDLE
snapshot command. For example, **in BUNDLE**, when the operator chooses
to save this local artifact:

```powershell
bundle.exe snapshot --db "<your BUNDLE database>" > "<your selected snapshot>.json"
```

The producer's top-level schema is `bundle-snapshot-1`.
HAVEN validates its bounded shape and projects recorded account balance and
available-balance subtotals for included active accounts, split by currency.
Unavailable/unknown included accounts are counted as withheld, not zero.
Recorded freshness states and observation-date bounds remain visible.
Active goal amounts are summed per currency; the remaining amount is the
sum of each goal's non-negative shortfall, so an overfunded goal does not
mask another underfunded goal. No account IDs, institutions, names, last
four digits, transaction descriptions, receipts or goal names are returned.

This is a historical snapshot, not live balance access, safe-to-spend or
financial advice. BUNDLE remains the authority for its own data and
calculations.

## BuildThread

Select an already saved JSON artifact from the local BuildThread operator's
review: either the exact `SQLiteThreadStateStore.get(thread_id=..., org_id=...)`
result (`projection` and `branches`), or the already produced
`BuildThreadApplication.explore_mutations(...)` response (`thread_state`,
`branches`, revision and summary fields). HAVEN does **not** open the
BuildThread database, call its API, request new candidate results, or
run an exploration. The source must already exist and be explicitly
selected by the user.

The inspector checks every branch's parent thread and revision against
the projection, rejects authority-bearing or inconsistent branches, and
displays the separately normalized fitness dimensions in input order.
The output uses branch number instead of source ID and omits raw objective,
descriptions, source strings, constraint details and candidate identities.
Null score dimensions remain null. Synthetic/stale/fallback and other
declared evidence classes remain visible. Scores are not money, predicted
probabilities, or guarantees; no score is used to rank or select a branch.

## Integration and limitations

Both features require explicit host registration with
`bundle_buildthread_releases()` and `bundle_buildthread_operations()`,
plus owner-only local operation authorization via the existing lifecycle.
Their only command is `inspect`, with `artifact_b64` holding one
standard-base64-encoded UTF-8 JSON artifact of at most 384 KiB decoded.
The file picker is a host responsibility. Cancellation must not invoke
inspection. Do not log, cache, persist, relay or add the raw input to
receipts. The result contains a SHA-256 of the selected bytes as
content identity, not proof of producer identity or freshness. Output is
non-authoritative, and the feature modules are not an export authorization.

No live user data, account connection, payment, trade, checkout, plan
selection or provider calls are supported. Unauthenticated JSON is not
proof of a real-world balance or a current BuildThread revision.
