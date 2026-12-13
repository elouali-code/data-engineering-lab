from dockerlint import parse


def test_skips_comments_and_blank_lines():
    ins = parse("# c\n\nFROM a:1\n")
    assert [(i.line, i.command, i.args) for i in ins] == [(3, "FROM", "a:1")]


def test_joins_continuations():
    ins = parse("RUN a \\\n  && b \\\n  && c\nCMD [\"x\"]")
    assert ins[0].args == "a && b && c"
    assert ins[0].line == 1 and ins[1].line == 4


def test_keyword_is_case_insensitive():
    assert parse("from x:1")[0].command == "FROM"


def test_dangling_continuation_kept():
    assert parse("RUN a \\")[0].args == "a"
