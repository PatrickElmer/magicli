import sys
from pathlib import Path

import pytest

from magicli import (
    cli,
    get_description,
    get_homepage,
    get_license_expression,
    get_output,
    get_project_name,
)


def test_correct_name_input(project, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "two")
    project("module.py", "two.py")
    cli()

    assert 'name = "two"' in Path("pyproject.toml").read_text(encoding="utf-8")


@pytest.mark.parametrize(("answer", "code"), [("y", None), ("n", 1)])
def test_overwrite_pyproject(project, run, monkeypatch, answer, code):
    monkeypatch.setattr("builtins.input", lambda _: answer)
    project("module.py", **{"pyproject.toml": "# original"})

    assert run(prog="magicli").code == code
    content = Path("pyproject.toml").read_text(encoding="utf-8")
    if answer == "y":
        assert 'name = "module"' in content
    else:
        assert content == "# original"


def test_empty_cli_name_failure(project, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "")
    project("module.py", "two.py")
    with pytest.raises(SystemExit) as error:
        get_project_name()
    assert error.value.code == 1


@pytest.mark.parametrize(
    ("git", "tag", "expected"),
    [
        (False, None, "Not a git repo. Run `git init`"),
        (True, None, "Specify the version with `git tag`"),
        (True, "v0.1.0", None),
    ],
)
def test_git_status(capsys, project, git_output, git, tag, expected):
    project(git=git)
    git_output["git", "tag"] = tag
    cli(name="_")
    err = capsys.readouterr().err
    if expected:
        assert expected in err
    else:
        assert "Specify the version" not in err


def test_get_output():
    assert get_output([sys.executable, "-c", "print(1)"]) == "1"
    assert get_output(["-"]) is None


def test_get_output_not_executable(tmp_path):
    script = tmp_path / "script"
    script.touch()
    assert get_output([str(script)]) is None


@pytest.mark.parametrize(
    ("remote", "expected"),
    [
        ("https://github.com/aa/bb.git", "https://github.com/aa/bb"),
        ("https://user:token@github.com/aa/bb.git", "https://github.com/aa/bb"),
        ("https://token@github.com/aa/bb", "https://github.com/aa/bb"),
        ("git@github.com:aa/bb.git", "https://github.com/aa/bb"),
        ("git@github.com:/aa/bb.git", "https://github.com/aa/bb"),
        ("git://host.org/r.git", "https://host.org/r"),
        (
            "https://git.example.com:8443/aa/bb.git?token=x#frag",
            "https://git.example.com:8443/aa/bb",
        ),
        ("deploy@host.example:team/repo", "https://host.example/team/repo"),
        ("git@host:123/repo.git", "https://host/123/repo"),
        ("ssh://u@host:2222/123/repo.git", "https://host/123/repo"),
        ("git@host:/123/git.git/", "https://host/123/git"),
        ("git@host:42labs/repo.git", "https://host/42labs/repo"),
        ("https://host/abc.git/", "https://host/abc"),
        ("git@host:repo@abc.git", "https://host/repo@abc"),
        ("https://[::1]:8443/repo", "https://[::1]:8443/repo"),
        ("https://u:p@host:443/x.git?token=33", "https://host:443/x"),
    ],
)
def test_get_homepage(remote, expected):
    assert get_homepage(remote) == expected


def test_missing_origin_omits_homepage(project):
    project("module.py", git=True)
    cli()
    assert "[project.urls]" not in Path("pyproject.toml").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "filename", ["module.py", "module/__init__.py", "src/module/__init__.py"]
)
def test_get_description(project, filename):
    project()
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '"""First  paragraph\nof docstring.\n\nSecond paragraph."""', encoding="utf-8"
    )
    assert get_description("module") == "First paragraph of docstring."


@pytest.mark.parametrize(
    "content",
    ['"""Docstring"""\ndef (:', '"""Docstring"""\n\0'],
    ids=["syntax_error", "null_byte"],
)
def test_get_description_unparsable(project, content):
    project(**{"module.py": content})
    assert get_description("module") is None


@pytest.mark.parametrize(
    ("content", "expression"),
    [
        ("Apache License", "Apache-2.0"),
        (" GNU GENERAL PUBLIC LICENSE ", "GPL-3.0-or-later"),
        ("", None),
    ],
)
def test_get_license_expression(content, expression):
    assert get_license_expression(content) == expression


@pytest.mark.parametrize("filename", ["LICENSE", "LICENSE.txt"])
def test_cli_with_license(project, filename):
    project(**{filename: "MIT License\n\nCopyright"})
    cli(name="name")
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")
    assert 'license = "MIT"' in pyproject
    assert f'license-files = ["{filename}"]' in pyproject


def test_cli_with_kwargs(capsys, project):
    project("README.md", "LICENSE")
    cli(
        name="name",
        author="Patrick Elmer",
        email="patrick@elmer.ws",
        description="docstring",
        homepage="https://github.com/PatrickElmer/magicli",
    )
    assert "Unknown license: LICENSE\n" in capsys.readouterr().err
    assert (
        Path("pyproject.toml").read_text(encoding="utf-8")
        == """\
[project]
name = "name"
dynamic = ["version"]
dependencies = ["magicli<3"]
authors = [{name="Patrick Elmer", email="patrick@elmer.ws"}]
readme = "README.md"
license-files = ["LICENSE"]
description = "docstring"

[project.scripts]
name = "magicli:magicli"

[project.urls]
Home = "https://github.com/PatrickElmer/magicli"

[build-system]
requires = ["setuptools>=80", "setuptools-scm[simple]>=8"]
build-backend = "setuptools.build_meta"
"""
    )
