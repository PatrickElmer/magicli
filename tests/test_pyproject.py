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


def test_overwrite_pyproject_toml(project, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "y")
    project("pyproject.toml", "module.py")
    cli()

    assert 'name = "module"' in Path("pyproject.toml").read_text(encoding="utf-8")


def test_empty_cli_name_failure(project, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "")
    project("module.py", "two.py")
    with pytest.raises(SystemExit) as error:
        get_project_name()
    assert error.value.code == 1


def test_with_git_repo_without_tag(capsys, project):
    project(git=True)
    cli(name="_")
    assert "Specify the version with `git tag`\n" in capsys.readouterr().err


def test_with_git_repo_with_tag(capsys, project, git_output):
    project(git=True)
    git_output["git", "tag"] = "v0.1.0"
    cli(name="_")
    assert "Specify the version with `git tag`" not in capsys.readouterr().err


def test_without_git_repo(capsys, project):
    project()
    cli(name="_")
    assert "Not a git repo. Run `git init`\n" in capsys.readouterr().err


def test_get_output():
    assert get_output([sys.executable, "-c", "print(1)"]) == "1"
    assert get_output(["-"]) is None


def test_get_output_not_executable(tmp_path):
    script = tmp_path / "script"
    script.write_text("#!/bin/sh\necho 1\n")
    script.chmod(0o644)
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
        ("ssh://git@gitlab.example.com:2222/g/r.git", "https://gitlab.example.com/g/r"),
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
        ("user@host:team/123.git", "https://host/team/123"),
        ("https://u:p@host:443/x.git?token=33", "https://host:443/x"),
    ],
)
def test_get_homepage(remote, expected):
    assert get_homepage(remote) == expected


@pytest.mark.parametrize("remote", [None, ""])
def test_missing_origin_omits_homepage(project, git_output, remote):
    project("module.py", git=True)
    git_output[("git", "remote", "get-url", "origin")] = remote
    assert get_homepage() is None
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
    cli(name="name", author="Patrick Elmer", email="patrick@elmer.ws")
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


def test_module_is_magicli(project, run, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "n")
    project("pyproject.toml", "module.py")
    assert run(prog="magicli").code == 1
