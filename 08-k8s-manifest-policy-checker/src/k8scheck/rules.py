"""Policy rules. Each rule is a function (manifests, ctx) -> list[Finding].

Rules are registered with @rule(id, severity) so adding a policy is one function.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterator

from .loader import Manifest, ref

ERROR, WARNING = "error", "warning"
WORKLOADS = {"Deployment", "StatefulSet", "DaemonSet", "Job"}


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str
    resource: str
    message: str


@dataclass
class Context:
    env: str = "dev"
    min_prod_replicas: int = 2
    extra: dict = field(default_factory=dict)


RuleFn = Callable[[list[Manifest], Context], Iterator[tuple[str, str]]]
REGISTRY: dict[str, tuple[str, RuleFn]] = {}


def rule(rule_id: str, severity: str):
    def deco(fn: RuleFn) -> RuleFn:
        REGISTRY[rule_id] = (severity, fn)
        return fn
    return deco


def pod_spec(m: Manifest) -> dict:
    return m.get("spec", {}).get("template", {}).get("spec", {}) or {}


def containers(m: Manifest) -> list[dict]:
    spec = pod_spec(m)
    return [*spec.get("containers", []), *spec.get("initContainers", [])]


def workloads(manifests: list[Manifest]) -> Iterator[Manifest]:
    return (m for m in manifests if m.get("kind") in WORKLOADS)


def image_tag(image: str) -> str | None:
    """Return the tag, '@digest' for digest pins, or None if untagged."""
    if "@" in image:
        return "@" + image.split("@", 1)[1]
    last = image.rsplit("/", 1)[-1]
    return last.split(":", 1)[1] if ":" in last else None


@rule("K001-image-tag-pinned", ERROR)
def image_pinned(manifests, ctx):
    for m in workloads(manifests):
        for c in containers(m):
            tag = image_tag(c.get("image", ""))
            if tag is None or tag == "latest":
                yield ref(m), f"container '{c.get('name')}' uses unpinned image '{c.get('image')}'"


@rule("K002-resource-limits", ERROR)
def resource_limits(manifests, ctx):
    for m in workloads(manifests):
        for c in containers(m):
            res = c.get("resources", {})
            for kind in ("requests", "limits"):
                missing = {"cpu", "memory"} - set(res.get(kind) or {})
                if missing:
                    yield ref(m), f"container '{c.get('name')}' lacks {kind} for {sorted(missing)}"


@rule("K003-no-privileged", ERROR)
def no_privileged(manifests, ctx):
    for m in workloads(manifests):
        for c in containers(m):
            if (c.get("securityContext") or {}).get("privileged"):
                yield ref(m), f"container '{c.get('name')}' runs privileged"
        for flag in ("hostNetwork", "hostPID", "hostIPC"):
            if pod_spec(m).get(flag):
                yield ref(m), f"pod sets {flag}=true"


@rule("K004-run-as-non-root", ERROR)
def non_root(manifests, ctx):
    for m in workloads(manifests):
        pod_level = (pod_spec(m).get("securityContext") or {}).get("runAsNonRoot")
        for c in containers(m):
            c_level = (c.get("securityContext") or {}).get("runAsNonRoot")
            effective = c_level if c_level is not None else pod_level
            if effective is not True:
                yield ref(m), f"container '{c.get('name')}' does not enforce runAsNonRoot"


@rule("K005-probes", WARNING)
def probes(manifests, ctx):
    for m in workloads(manifests):
        if m["kind"] == "Job":
            continue
        for c in pod_spec(m).get("containers", []):
            for probe in ("readinessProbe", "livenessProbe"):
                if probe not in c:
                    yield ref(m), f"container '{c.get('name')}' has no {probe}"


@rule("K006-prod-replicas", ERROR)
def prod_replicas(manifests, ctx):
    if ctx.env != "prod":
        return
    for m in manifests:
        if m.get("kind") == "Deployment":
            replicas = m.get("spec", {}).get("replicas", 1)
            if replicas < ctx.min_prod_replicas:
                yield ref(m), f"replicas={replicas} < {ctx.min_prod_replicas} required in prod"


@rule("K007-service-selector", ERROR)
def service_selector(manifests, ctx):
    """A Service selector must match the pod labels of at least one workload."""
    pods = [
        (m.get("spec", {}).get("template", {}).get("metadata", {}).get("labels") or {})
        for m in workloads(manifests)
    ]
    for m in manifests:
        if m.get("kind") != "Service":
            continue
        selector = m.get("spec", {}).get("selector") or {}
        if not any(selector and selector.items() <= labels.items() for labels in pods):
            yield ref(m), f"selector {selector} matches no workload pod labels"


@rule("K008-service-target-port", ERROR)
def target_port(manifests, ctx):
    """Numeric targetPorts must be exposed by a container of a selected workload."""
    for m in manifests:
        if m.get("kind") != "Service":
            continue
        selector = m.get("spec", {}).get("selector") or {}
        selected = [
            w for w in workloads(manifests)
            if selector and selector.items()
            <= (w.get("spec", {}).get("template", {}).get("metadata", {}).get("labels") or {}).items()
        ]
        if not selected:
            continue  # reported by K007
        exposed = {
            p.get("containerPort") for w in selected for c in containers(w)
            for p in c.get("ports", [])
        }
        for port in m.get("spec", {}).get("ports", []):
            target = port.get("targetPort", port.get("port"))
            if isinstance(target, int) and target not in exposed:
                yield ref(m), f"targetPort {target} is not a containerPort of the selected pods"


@rule("K009-deployment-selector", ERROR)
def deployment_selector(manifests, ctx):
    for m in manifests:
        if m.get("kind") != "Deployment":
            continue
        match = m.get("spec", {}).get("selector", {}).get("matchLabels") or {}
        labels = m.get("spec", {}).get("template", {}).get("metadata", {}).get("labels") or {}
        if not match or not match.items() <= labels.items():
            yield ref(m), "spec.selector.matchLabels does not match pod template labels"
