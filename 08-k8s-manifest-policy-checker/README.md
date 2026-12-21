# 08 – Kubernetes Manifest Policy Checker

**Level: Intermediate**

## Goal
Learn how to catch Kubernetes misconfigurations *before* they reach a cluster, the way
`kustomize build | conftest` or `kube-linter` does in CI. The project renders a base
plus an environment overlay, then evaluates a registry of policy rules (security,
reliability, wiring consistency) and returns a CI-friendly exit code. No cluster needed.

## Architecture

```mermaid
flowchart LR
    B[manifests/base/*.yaml] --> L[loader.py<br/>multi-doc YAML]
    O[overlays/<env>/patch.yaml] --> P[overlay.py<br/>strategic-merge subset]
    L --> P
    P --> E[engine.py<br/>run rules]
    R[rules.py<br/>@rule registry K001..K009] --> E
    E --> REP[report.py<br/>text / JSON]
    E --> X[exit code 0 / 1 / 2]
```

## Tech stack
Python 3.10+, PyYAML, pytest. No cloud, no API key.

## How to run
```bash
cd 08-k8s-manifest-policy-checker
make install
make test        # 30 tests
make run         # base + prod overlay -> OK
make run-bad     # deliberately broken manifests -> findings, exit code 1
PYTHONPATH=src python -m k8scheck manifests/base --env prod            # fails K006: 1 replica
PYTHONPATH=src python -m k8scheck manifests/bad --format json --strict
```
Exit codes: `0` clean, `1` policy errors (or any finding with `--strict`), `2` usage/input error.

## How it works
- `loader.py` – reads files/directories of multi-document YAML; rejects documents without `kind`.
- `overlay.py` – `merge()` implements a subset of strategic merge: dicts merge recursively, lists of
  objects with a `name` merge per item (so patching one container keeps the others), other lists are replaced.
  A patch whose target does not exist raises an error instead of being silently ignored.
- `rules.py` – each rule is a generator decorated with `@rule(id, severity)`:

  | Rule | Severity | Checks |
  |------|----------|--------|
  | K001 | error | image pinned to a tag (not `latest`/untagged); digests accepted |
  | K002 | error | cpu/memory requests and limits |
  | K003 | error | no `privileged`, `hostNetwork`, `hostPID`, `hostIPC` |
  | K004 | error | `runAsNonRoot` (container level overrides pod level) |
  | K005 | warning | readiness and liveness probes |
  | K006 | error | replicas >= 2 in prod only (context-dependent rule) |
  | K007 | error | Service selector matches some pod labels |
  | K008 | error | numeric `targetPort` is an exposed `containerPort` |
  | K009 | error | Deployment `selector.matchLabels` ⊆ template labels |
- `engine.py` – runs the registry, supports disabling rules, computes the exit code.
- `cli.py`, `report.py` – argument parsing and text/JSON output.
- `manifests/` – a good base, `dev`/`prod` overlays, and a `bad/` set that trips most rules.

## Key concepts to study
- Shift-left validation and policy-as-code (OPA/Conftest, Kyverno, kube-linter).
- Kustomize bases/overlays and strategic merge patch semantics (merge keys).
- Requests vs limits, QoS classes; liveness vs readiness probes.
- Pod security: non-root, privilege escalation, host namespaces, read-only root FS.
- Label selectors: why a Service/Deployment selector mismatch fails silently at runtime.
- Severity levels and gating CI (errors block, warnings inform, `--strict`).

## Possible improvements
- Add rules: NetworkPolicy presence, PodDisruptionBudget for prod, `securityContext.capabilities.drop: [ALL]`.
- Support Kustomize's `patchesJSON6902` and `$patch: delete`.
- Validate against the official JSON schemas (`kubeconform`).
- SARIF output for GitHub code scanning; a pre-commit hook and GitHub Actions job.
- Per-resource suppressions via annotations.

## Interview questions
1. **Why pin image tags or digests?** Mutable tags like `latest` make deployments non-reproducible and rollbacks unreliable; digests are immutable.
2. **Requests vs limits?** Requests drive scheduling and QoS; limits cap usage (CPU is throttled, memory overuse is OOM-killed).
3. **Liveness vs readiness probe?** Liveness restarts a stuck container; readiness removes the pod from Service endpoints without restarting it.
4. **Why does a Service with a wrong selector not error at apply time?** The API only stores it; the endpoints list is simply empty, so traffic fails at runtime—hence a static check.
5. **Why merge containers by `name` in a patch?** `containers` is a list; a merge key lets an overlay change one container without replacing the whole list (Kubernetes uses `patchMergeKey: name`).
