"""`onepledge-eval` on the command line: usage errors, help, expected failures (SPEC 19, 20.1, 2.3)."""

from __future__ import annotations

import io
import json
import shutil
from pathlib import Path

import pytest

from eval_testkit.children import run_eval
from eval_testkit.env_files import set_values
from onepledge_evaluation.interface.cli import main
from onepledge_evaluation.interface.output import WIDTH, Console
from onepledge_evaluation.settings import running_environment
from onepledge_testtools import processes
from onepledge_testtools.command_lines import Option, malformed, usage_problems
from onepledge_testtools.scratch_databases import admin_url, new_name

REPOSITORY = Path(__file__).resolve().parents[2]
UNREACHABLE = "PostgreSQL is not reachable at PG_ADMIN_URL"

# SPEC_DECISIONS 121: every command with about a dozen malformed command lines.
COMMAND_LINES = {
    "env init": (["env", "init"], []),
    "stack up": (["stack", "up"], []),
    "stack env": (["stack", "env", "bank-harbor"], []),
    "db reset": (["db", "reset"], []),
    "seed": (["seed"], [Option("--data-dir", "var/data/x")]),
    "replay": (
        ["replay"],
        [Option("--data-dir", "var/data/x"), Option("--until-step", "S07", checked=True, required=False)],
    ),
    "score": (["score"], [Option("--data-dir", "var/data/x")]),
    "scorecard": (
        ["scorecard"],
        [Option("--seed", "1", checked=True), Option("--profile", "small", checked=True)],
    ),
    "demo": (["demo"], [Option("--seed", "1", checked=True), Option("--profile", "small", checked=True)]),
}
CASES = [
    (name, label, argv)
    for name, (command, options) in COMMAND_LINES.items()
    for label, argv in malformed(command, options).items()
]


@pytest.mark.unit
@pytest.mark.parametrize(("name", "label", "argv"), CASES, ids=[f"{c[0]}: {c[1]}" for c in CASES])
def test_a_malformed_command_line_is_a_usage_error_in_the_products_words(
    name: str, label: str, argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    del name, label
    out, err = io.StringIO(), io.StringIO()
    with pytest.raises(SystemExit) as raised:
        main(argv, Console(out, err), root=REPOSITORY, environ={})
    captured = capsys.readouterr()
    assert (
        usage_problems(argv, raised.value.code, out.getvalue() + captured.out, err.getvalue() + captured.err)
        == []
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["env"],
        ["env", "init"],
        ["stack"],
        ["stack", "env"],
        ["db"],
        ["db", "reset"],
        ["seed"],
        ["replay"],
        ["score"],
        ["scorecard"],
        ["demo"],
    ],
)
def test_every_command_has_help_text_of_at_most_100_columns(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as raised:
        main([*argv, "--help"], Console(io.StringIO(), io.StringIO()), root=REPOSITORY, environ={})
    text = capsys.readouterr().out
    assert raised.value.code == 0
    assert text.startswith("usage: onepledge-eval")
    assert all(len(line) <= WIDTH for line in text.splitlines())


@pytest.mark.integration
def test_a_missing_env_file_is_one_sentence_and_exit_1(tmp_path: Path) -> None:
    out, err = io.StringIO(), io.StringIO()
    assert main(["stack", "up"], Console(out, err), root=tmp_path, environ={}) == 1
    assert err.getvalue() == "There is no .env in this directory; run make env first.\n"
    assert out.getvalue() == ""


def working_directory(tmp_path: Path) -> Path:
    shutil.copy(REPOSITORY / ".env.example", tmp_path / ".env.example")
    assert (
        main(["env", "init", "--quiet"], Console(io.StringIO(), io.StringIO()), root=tmp_path, environ={})
        == 0
    )
    return tmp_path


@pytest.mark.integration
def test_env_init_twice_leaves_the_file_alone_and_says_so(tmp_path: Path) -> None:
    root = working_directory(tmp_path)
    before = (root / ".env").read_bytes()
    out = io.StringIO()
    assert main(["env", "init"], Console(out, io.StringIO()), root=root, environ={}) == 0
    assert out.getvalue() == "env: .env already exists and was not changed (FORCE=1 replaces it)\n"
    assert (root / ".env").read_bytes() == before
    document = io.StringIO()
    assert main(["env", "init", "--json"], Console(document, io.StringIO()), root=root, environ={}) == 0
    assert json.loads(document.getvalue()) == {"ok": True, "path": ".env", "written": False, "filled": 0}


@pytest.mark.integration
def test_an_unreachable_postgresql_is_one_sentence_for_every_command_that_needs_it(tmp_path: Path) -> None:
    root = working_directory(tmp_path)
    set_values(root, {"PG_ADMIN_URL": "postgresql://postgres@127.0.0.1:1/postgres"})
    environ = running_environment()
    for argv in (["db", "up"], ["stack", "up"], ["scorecard", "--seed", "1", "--profile", "small"]):
        err = io.StringIO()
        assert main(argv, Console(io.StringIO(), err), root=root, environ=environ) == 1
        assert err.getvalue().replace("\n  ", " ").startswith(UNREACHABLE), argv
        assert "Traceback" not in err.getvalue()


@pytest.mark.integration
def test_a_value_changed_in_env_wins_over_the_same_variable_in_the_shell(tmp_path: Path) -> None:
    """The reviewer setup exports .env into the shell; a value changed in the file afterwards counts."""
    root = working_directory(tmp_path)
    shell = {**running_environment(), "PG_ADMIN_URL": "postgresql://postgres@localhost:55432/postgres"}
    set_values(root, {"PG_ADMIN_URL": "postgresql://postgres@127.0.0.1:1/postgres"})
    err = io.StringIO()
    assert main(["db", "up"], Console(io.StringIO(), err), root=root, environ=shell) == 1
    assert err.getvalue().replace("\n  ", " ").startswith(UNREACHABLE)


@pytest.mark.integration
def test_stack_env_prints_export_lines_a_shell_can_evaluate_without_an_owner_url(tmp_path: Path) -> None:
    root = working_directory(tmp_path)
    out = io.StringIO()
    assert main(["stack", "env", "bank-harbor"], Console(out, io.StringIO()), root=root, environ={}) == 0
    lines = out.getvalue().splitlines()
    assert all(line.startswith("export ") for line in lines)
    names = [line.split("=", 1)[0].removeprefix("export ") for line in lines]
    assert "DATABASE_URL" in names and "JWT_SECRET" in names
    assert "MIGRATION_DATABASE_URL" not in names and "PG_ADMIN_URL" not in names
    assert "_owner" not in out.getvalue()


@pytest.mark.integration
def test_stack_status_of_a_stopped_stack_lists_every_service_down(tmp_path: Path) -> None:
    root = working_directory(tmp_path)
    set_values(root, {"ONEPLEDGE_PORT_BASE": "39000"})
    out = io.StringIO()
    assert main(["stack", "status"], Console(out, io.StringIO()), root=root, environ={}) == 0
    lines = out.getvalue().splitlines()
    assert lines[0] == "OnePledge layer 1 stack, prefix onepledge, port base 39000"
    assert lines[1].split() == ["Service", "PID", "Port", "State"]
    assert [line.split()[0] for line in lines[2:9]] == [
        "registry-fake",
        "keyholder-1-fake",
        "keyholder-2-fake",
        "outside-records",
        "bank-harbor",
        "bank-northgate",
        "bank-calder",
    ]
    assert all(line.split()[-1] == "down" for line in lines[2:9])
    assert lines[-1] == "0 of 7 services up"


def _data_set(tmp_path: Path) -> Path:
    command = shutil.which("onepledge-datagen")
    assert command is not None
    out = tmp_path / "data"
    generated = processes.run([command, "generate", "--seed", "5", "--profile", "small", "--out", str(out)])
    assert generated.returncode == 0, generated.stderr
    return out


@pytest.mark.integration
def test_a_reader_that_closes_early_never_changes_the_exit_code(tmp_path: Path) -> None:
    """SPEC_DECISIONS 159: `| head -0` leaves the command's own outcome, success or failure."""
    root = working_directory(tmp_path)
    # a prefix with no databases: `seed` writes its first line, then fails on the missing database
    set_values(root, {"PG_ADMIN_URL": admin_url(), "ONEPLEDGE_DB_PREFIX": new_name("p")})
    env = running_environment()
    seed = ["seed", "--data-dir", str(_data_set(tmp_path))]
    for arguments, expected in ((["stack", "status"], 0), (seed, 1)):
        opened = run_eval(root, arguments, env, closed_reader=False)
        assert opened.code == expected and opened.out, (arguments, opened.err)
        closed = run_eval(root, arguments, env, closed_reader=True)
        assert closed.code == expected, (arguments, closed.err)
        assert "Unexpected error" not in closed.err and "BrokenPipe" not in closed.err
