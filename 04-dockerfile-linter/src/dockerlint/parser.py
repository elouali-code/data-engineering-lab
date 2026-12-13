"""Parse a Dockerfile into a list of instructions.

Handles the three things a naive line-by-line split gets wrong:
comments, blank lines and backslash line continuations.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Instruction:
    line: int        # 1-based line where the instruction starts
    command: str     # upper-cased keyword, e.g. "FROM"
    args: str        # everything after the keyword, continuations joined


def parse(text: str) -> list[Instruction]:
    instructions: list[Instruction] = []
    buffer: list[str] = []
    start = 0
    for number, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        # Comments and blank lines are skipped (also inside continuations).
        if not stripped or stripped.startswith("#"):
            continue
        if not buffer:
            start = number
        if stripped.endswith("\\"):
            buffer.append(stripped[:-1].strip())
            continue
        buffer.append(stripped)
        joined = " ".join(part for part in buffer if part)
        buffer = []
        command, _, args = joined.partition(" ")
        instructions.append(Instruction(start, command.upper(), args.strip()))
    if buffer:  # file ended on a dangling continuation
        command, _, args = " ".join(buffer).partition(" ")
        instructions.append(Instruction(start, command.upper(), args.strip()))
    return instructions
