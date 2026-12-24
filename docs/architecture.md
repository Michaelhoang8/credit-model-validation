# Architecture and design decisions

```mermaid
flowchart LR
    XLS[Preserved UCI XLS + SHA-256] --> V[Source validation]
    V --> G[Behavioral fingerprints + grouped split]
    G --> T[Training preprocessing + 2 estimators]
    G --> C[Separate calibration partition]
    T --> C
    C --> S[Selection metrics + persisted decision]
    S --> E[Locked-test evaluation + reports]
    S --> A[skops artifacts + lineage manifests]
    A --> R[Transactional SQLite registry]
    R --> H[Local probability HTTP service]
    E --> UI[Calibration review UI]
    H --> F[HTTP failure and rollback evidence]
    F --> UI
```

## Integrity boundary

This repository trusts its own reviewed local build and code. It is not an arbitrary model marketplace or signature-verification service. An actor who can replace code, every manifest and the registry can defeat local hashes; hashes detect inconsistency/corruption, not publisher identity.

The loader accepts only declared local version IDs and the fixed `model.skops` filename. It validates runtime version, schema, source, split, experiment and decision hashes. Artifact gates must match the frozen decision. Registered manifest hashes are immutable. Model bytes are hashed **before** type inspection or deserialization, and those same bytes are decoded.

The code-owned allowlist covers five reviewed sklearn 1.7.2 internals required by histogram boosting. Unknown types fail closed. No arbitrary artifact-provided type names are automatically trusted. No pickle loader exists.

Serving caches the decoded model but rechecks its registered manifest, lineage and bytes on every batch. This intentional integrity cost is included in latency. If bytes change after warming the cache, scoring returns 503 without silently continuing or selecting a fallback. Training and serving share the same probability function and canonical feature order.

## Release transaction

`BEGIN IMMEDIATE` serializes writers. A caller supplies `expected_generation`; stale writers fail. Release verifies the registration/artifact, updates the pointer and appends an event in one SQLite transaction. A controlled exception before commit rolls back both state and history. Tests prove two simultaneous writers starting at generation zero cannot both commit.

Rollback requires a previously successful release and rechecks its artifact. Generations remain monotonic. Requests capture a version/generation pair; one started before a release may complete with the older pair. A caller can require the current generation and receive 409 if stale.

## API boundary

The standard-library server binds to loopback. JSON requires the exact schema and 19 feature names. Duplicate keys, extra/protected fields, unsupported categories, nonfinite values, booleans, fractions and oversized batches fail. Amounts have a ±100,000,000 envelope; limits are positive and payment amounts nonnegative. Batch size is 1–128 rows and body size is at most 300,000 bytes.

Responses contain probabilities, model version, generation and out-of-training-range fields. Range warnings do not establish validity for a new population. No individual decision threshold exists. Authentication, TLS, rate limiting, distributed coordination, signed artifacts and production autoscaling are outside this local implementation.

## Reproducibility

Hash-bearing JSON/CSV use explicit LF newlines. XLS and skops are binary. A Windows/Linux Git checkout therefore preserves lineage bytes. A clean-room rebuild refits both candidates from the accepted workbook and compares split bytes, release decisions and all held-out probabilities to a 1e-8 absolute tolerance. Serialization ZIP bytes need not match between refits; decoded behavior is verified.

CI installs pinned dependencies/browser binaries, then data/model validation uses checked-in inputs without dataset/API network calls. No paid service, secret or cloud account is required. CI uploads generated verification reports. Local screenshots and the recording come from the same automated browser workflow.
