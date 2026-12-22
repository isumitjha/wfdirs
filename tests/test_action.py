"""The composite action's own scripts, run with bash as a GitHub runner would run them."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
ACTION = (ROOT / "action.yml").read_text()
WORKFLOWS = {path.name: path.read_text() for path in (ROOT / ".github" / "workflows").glob("*.yml")}
BASH = shutil.which("bash") or "bash"
SRC = ".github/workflows-src"


def scripts(text):
    """The `run:` scripts in a workflow or action file, by step id (or line number)."""
    found, lines, step = {}, text.splitlines(), ""
    for number, line in enumerate(lines):
        if re.match(r"\s*- ", line):
            step = str(number)
        if match := re.match(r"\s*-? ?id: (\S+)$", line):
            step = match[1]
        if match := re.match(r"(\s*)run: \|$", line):
            indent = len(match[1]) + 2
            body = []
            for next_line in lines[number + 1 :]:
                if next_line.strip() and not next_line.startswith(" " * indent):
                    break
                body.append(next_line[indent:])
            found[step] = "\n".join(body).strip() + "\n"
        elif match := re.match(r"\s*(?:- )?run: (.+)$", line):
            found[step] = match[1] + "\n"
    return found


def test_the_script_never_contains_expressions():
    """Inputs reach the scripts as environment variables: an expression in a script would paste
    its value into the code, and a crafted value could run commands."""
    found = scripts(ACTION)
    assert set(found) == {"python", "check"}
    assert [step for step, script in found.items() if "${{" in script] == []


def test_the_action_uses_no_other_action_and_no_token():
    assert "uses:" not in ACTION
    assert "token" not in ACTION.lower()


@pytest.mark.parametrize("text", WORKFLOWS.values(), ids=WORKFLOWS.keys())
def test_workflows_pin_actions_and_read_only_contents(text):
    for action, comment in re.findall(r"uses: (\S+)(.*)", text):
        if action != "./":
            assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", action), action
            assert re.fullmatch(r" # v\d+\.\d+\.\d+", comment), action
    assert re.search(r"^permissions:\n  contents: read\n\n", text, re.MULTILINE)


def bash(script, env, cwd):
    """Run `script` as the runner does (`bash --noprofile --norc -eo pipefail`)."""
    return subprocess.run(
        [BASH, "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
        env=env,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def runner(tmp_path):
    """A GitHub runner's environment for the action's steps, without any real GitHub."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "python3").symlink_to(sys.executable)
    return {
        "PATH": f"{bin_dir}{os.pathsep}/usr/bin{os.pathsep}/bin",
        "HOME": str(tmp_path),
        "GITHUB_ACTION_PATH": str(ROOT),
        "GITHUB_OUTPUT": str(tmp_path / "output"),
        "RUNNER_TOOL_CACHE": str(tmp_path / "toolcache"),
    }


def test_setup_finds_python(runner, tmp_path):
    result = bash(scripts(ACTION)["python"], runner, tmp_path)
    assert result.returncode == 0, result.stderr
    found = (tmp_path / "output").read_text().removeprefix("path=").strip()
    assert os.path.samefile(found, sys.executable)


def test_setup_fails_without_python(runner, tmp_path):
    result = bash(scripts(ACTION)["python"], runner | {"PATH": "/nonexistent"}, tmp_path)
    assert result.returncode == 2
    assert "found no Python 3.13 or later" in result.stdout


def check(runner, workspace, root="."):
    env = runner | {"WFDIRS_PYTHON": sys.executable, "WFDIRS_ROOT": root}
    return bash(scripts(ACTION)["check"], env, workspace)


def test_the_self_test_fixture_is_up_to_date(runner):
    result = check(runner, ROOT, "tests/fixtures/repo")
    assert (result.returncode, result.stdout) == (0, "wfdirs: 2 workflows up to date\n")


def test_problems_become_annotations_on_their_files(runner, tmp_path):
    shutil.copytree(ROOT / "tests" / "fixtures" / "repo", tmp_path / "repo")
    source = tmp_path / "repo" / SRC / "deploy" / "api.yml"
    source.write_text(source.read_text().replace("shared/build.yml", "shared/missing.yml"))
    result = check(runner, tmp_path, "repo")
    assert result.returncode == 1
    assert result.stdout.splitlines() == [
        (
            f"::error file=repo/{SRC}/deploy/api.yml,line=7,title=wfdirs::"
            "./.github/workflows-src/shared/missing.yml has no source file"
        ),
        (
            "::error file=repo/.github/workflows/deploy--api.yml,title=wfdirs::out of date with "
            f"{SRC}/deploy/api.yml; run wfdirs build"
        ),
        "wfdirs: 2 problems found",
    ]


def test_an_error_fails_the_step_with_two(runner, tmp_path):
    result = check(runner, tmp_path)
    assert result.returncode == 2
    assert f"there is no {SRC} folder" in result.stderr


def test_a_root_that_looks_like_an_option_is_a_folder(runner, tmp_path):
    shutil.copytree(ROOT / "tests" / "fixtures" / "repo", tmp_path / "--force")
    result = check(runner, tmp_path, "--force")
    assert (result.returncode, result.stdout) == (0, "wfdirs: 2 workflows up to date\n")
