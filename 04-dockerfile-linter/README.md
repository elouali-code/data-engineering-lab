# 04 - Dockerfile Linter

**Level: Beginner**

## Goal
Learn Dockerfile best practices by implementing them as lint rules: reproducible builds, small layers, good caching, safe runtime. No Docker daemon is needed to run it.

## Architecture
```
Dockerfile ──> parser.py ──> [Instruction(line, command, args)] ──> rules.py (8 rule functions) ──> [Finding] ──> CLI report + exit code
```

## Tech stack
Python 3.10+ (standard library only), pytest.

## How to run
```bash
make install
make test
make lint-good   # clean, exit 0
make lint-bad    # prints findings, exit 1
PYTHONPATH=src python -m dockerlint path/to/Dockerfile --strict   # warnings fail too
```

## How it works
- `src/dockerlint/parser.py`: turns text into instructions, skipping comments and joining `\` continuations.
- `src/dockerlint/rules.py`: each rule is a small generator yielding `Finding`s. Rules: DL001 unpinned base image, DL002 root user in last stage, DL003 `apt-get install` without `-y`, DL004 apt cache not cleaned, DL005 pip cache, DL006 ADD vs COPY, DL007 no HEALTHCHECK, DL008 cache-busting `COPY . .`, DL009 shell-form CMD.
- `src/dockerlint/__main__.py`: CLI; exit code 1 on errors (or any finding with `--strict`), so it can gate CI.
- `examples/`: a deliberately bad and a clean Dockerfile. `tests/`: unit tests per rule plus both examples.

## Key concepts to study
- Image layers and the build cache; instruction order matters.
- Tags vs digests; why `latest` is not reproducible.
- Exec form vs shell form, PID 1 and signal handling.
- Running as non-root; multi-stage builds (only the last stage ships).
- Rules as small pure functions: easy to test and extend.

## Possible improvements
- Add `.dockerignore` checks, `EXPOSE`/`WORKDIR` rules, `# nolint` comments.
- Output JSON/SARIF and run it in GitHub Actions.
- Compare against hadolint's rule set.

## Interview questions
1. **Why avoid `FROM python:latest`?** The tag moves, so builds are not reproducible and can break silently; pin a version or digest.
2. **Why copy `requirements.txt` before the sources?** Docker caches layers; the dependency layer is rebuilt only when requirements change.
3. **Shell form vs exec form CMD?** Shell form runs under `/bin/sh -c`, so the app is not PID 1 and may not receive SIGTERM; exec form runs it directly.
4. **Why clean apt lists in the same RUN?** Files deleted in a later layer still exist in earlier ones, so the image stays large.
5. **Why run as non-root?** It limits the damage of a container escape or compromised process.
