"""Lint rules. Each rule takes the instruction list and yields findings."""
from dataclasses import dataclass
from typing import Callable, Iterable

from .parser import Instruction, parse


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str  # "error" or "warning"
    line: int
    message: str


Rule = Callable[[list[Instruction]], Iterable[Finding]]


def _image_ref(args: str) -> str:
    """Return the image of a FROM line, ignoring flags and 'AS name'."""
    parts = [p for p in args.split() if not p.startswith("--")]
    return parts[0] if parts else ""


def _tag(image: str) -> str | None:
    if "@sha256:" in image:
        return "digest"
    last = image.rsplit("/", 1)[-1]
    return last.split(":", 1)[1] if ":" in last else None


def pinned_base_image(ins):
    """DL001: 'latest' or untagged images make builds non-reproducible."""
    for i in ins:
        if i.command != "FROM":
            continue
        image = _image_ref(i.args)
        if image == "scratch":
            continue
        tag = _tag(image)
        if tag is None or tag == "latest":
            yield Finding("DL001", "error", i.line,
                          f"Base image '{image}' is not pinned to a version tag.")


def non_root_user(ins):
    """DL002: the final stage should not run as root."""
    last_from = max((n for n, i in enumerate(ins) if i.command == "FROM"), default=None)
    if last_from is None:
        return
    users = [i for i in ins[last_from:] if i.command == "USER"]
    if not users or users[-1].args.split(":")[0] in ("root", "0"):
        yield Finding("DL002", "warning", ins[last_from].line,
                      "Final stage runs as root; add a non-root USER.")


def apt_best_practices(ins):
    """DL003/DL004: apt-get install needs -y and cache cleanup in one layer."""
    for i in ins:
        if i.command != "RUN" or "apt-get install" not in i.args:
            continue
        if "-y" not in i.args and "--yes" not in i.args:
            yield Finding("DL003", "error", i.line,
                          "apt-get install without -y will hang waiting for input.")
        if "rm -rf /var/lib/apt/lists" not in i.args:
            yield Finding("DL004", "warning", i.line,
                          "Remove /var/lib/apt/lists in the same RUN to keep the layer small.")


def pip_no_cache(ins):
    """DL005: pip caches wheels inside the image unless told not to."""
    for i in ins:
        if i.command == "RUN" and "pip install" in i.args and "--no-cache-dir" not in i.args:
            yield Finding("DL005", "warning", i.line,
                          "Use 'pip install --no-cache-dir' to avoid bloating the image.")


def add_vs_copy(ins):
    """DL006: ADD has implicit magic (URLs, tar extraction); prefer COPY."""
    for i in ins:
        if i.command != "ADD":
            continue
        src = i.args.split()[0] if i.args.split() else ""
        if not (src.startswith(("http://", "https://")) or ".tar" in src):
            yield Finding("DL006", "warning", i.line, "Use COPY instead of ADD for local files.")


def healthcheck_present(ins):
    """DL007: a HEALTHCHECK lets orchestrators detect a hung container."""
    if ins and not any(i.command == "HEALTHCHECK" for i in ins):
        yield Finding("DL007", "warning", 1, "No HEALTHCHECK instruction defined.")


def copy_before_install(ins):
    """DL008: 'COPY . .' before dependency install busts the layer cache on every edit."""
    seen_full_copy = None
    for i in ins:
        if i.command == "COPY" and i.args.split()[-2:-1] in (["."], ["./"]) and "--from" not in i.args:
            seen_full_copy = seen_full_copy or i
        elif i.command == "RUN" and seen_full_copy and (
                "pip install" in i.args or "npm install" in i.args or "npm ci" in i.args):
            yield Finding("DL008", "warning", seen_full_copy.line,
                          "Copy only the dependency manifest first, install, then copy the sources.")
            return


def shell_form_cmd(ins):
    """DL009: shell-form CMD/ENTRYPOINT wraps the process in /bin/sh, which swallows signals."""
    for i in ins:
        if i.command in ("CMD", "ENTRYPOINT") and not i.args.startswith("["):
            yield Finding("DL009", "warning", i.line,
                          f"Use exec form (JSON array) for {i.command} so SIGTERM reaches your process.")


RULES: list[Rule] = [pinned_base_image, non_root_user, apt_best_practices, pip_no_cache,
                     add_vs_copy, healthcheck_present, copy_before_install, shell_form_cmd]


def lint(text: str) -> list[Finding]:
    instructions = parse(text)
    findings = [f for rule in RULES for f in rule(instructions)]
    return sorted(findings, key=lambda f: (f.line, f.rule))
