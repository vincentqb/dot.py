import os
import subprocess
from pathlib import Path

import pytest
from conftest import skipna

# Test each of:
# dot.py --help
# ./dot.py --help
# PYTHONPATH=./ python -m dot --help


def run_cli(cli, args, *, cwd=None, env=None):
    repository = Path(__file__).resolve().parents[2]
    command = cli.split(" ")
    if command[0] == "./dot.py":
        command[0] = str(repository / "dot.py")
    child_env = {**os.environ, "PYTHONPATH": str(repository), **(env or {})}
    return subprocess.run(command + args, check=False, capture_output=True, text=True, cwd=cwd, env=child_env)


@pytest.mark.parametrize("cli", [skipna("dot.py"), skipna("./dot.py"), "python -m dot"])
@pytest.mark.parametrize("command", ["link", "unlink"])
@pytest.mark.parametrize("home_folder", ["home", "not_a_home"])
@pytest.mark.parametrize("dry_run", [False, True])
def test_error_code_cli(cli, root, command, home_folder, dry_run):
    home = root / home_folder
    profile = root / "not_a_profile"

    call = [command, str(profile)] + (["--dry-run"] if dry_run else [])
    result = run_cli(cli, call, env={"HOME": str(home)})

    assert result.returncode == 1
    # A missing home is reported and the profile is never looked at;
    # with a home present only the missing profile is reported.
    warned, silent = ("Folder", "Profile") if home_folder == "not_a_home" else ("Profile", "Folder")
    assert warned in result.stderr
    assert silent not in result.stderr
    assert home.is_dir() != (home_folder != "home")
    assert not profile.is_dir()


@pytest.mark.parametrize("cli", [skipna("dot.py"), skipna("./dot.py"), "python -m dot"])
@pytest.mark.parametrize("command", [None, "link", "unlink"])
def test_error_code_help_cli(cli, root, command):
    command = [command] if command else []

    result = run_cli(cli, command + ["-h"])
    assert result.returncode == 0
    if command:
        assert "--dry-run" in result.stdout


@pytest.mark.parametrize("cli", [skipna("dot.py"), skipna("./dot.py"), "python -m dot"])
@pytest.mark.parametrize("command", [None, "link", "unlink"])
def test_error_code_missing_cli(cli, root, command):
    command = [command] if command else []

    result = run_cli(cli, command)
    assert result.returncode == 2


@pytest.mark.parametrize("cli", [skipna("dot.py"), skipna("./dot.py"), "python -m dot"])
@pytest.mark.parametrize("option", [["--home", "x"], ["--prefix", ""], ["-p", "_"], ["-r"], ["--no-dry-run"]])
def test_removed_options_cli(cli, root, option):
    home = root / "home"
    profile = root / "default"
    profile.mkdir()
    (profile / "bashrc").write_text("set -o vi")

    result = run_cli(cli, ["link", *option, str(profile)], env={"HOME": str(home)})

    assert result.returncode == 2
    assert list(home.iterdir()) == []


@pytest.mark.parametrize("cli", [skipna("dot.py"), skipna("./dot.py"), "python -m dot"])
def test_home_path_with_spaces_cli(cli, root):
    home = root / "home with spaces"
    profile = root / "profile with spaces"
    home.mkdir()
    profile.mkdir()
    source = profile / "bashrc"
    source.write_text("set -o vi")

    result = run_cli(cli, ["link", str(profile)], env={"HOME": str(home)})

    assert result.returncode == 0, result.stderr
    assert (home / ".bashrc").readlink() == source


@pytest.mark.parametrize("cli", [skipna("dot.py"), skipna("./dot.py"), "python -m dot"])
@pytest.mark.parametrize("dry_run", [False, True])
def test_config_cli(cli, root, dry_run):
    home = root / "home"
    config = home / ".config"
    config.mkdir()
    existing = config / "unmanaged"
    existing.write_text("local state")
    profile = root / "default"
    (profile / "config" / "nvim").mkdir(parents=True)
    (profile / "config" / "nvim" / "init.lua").write_text("vim.o.number = true")
    (profile / "config" / "starship.toml").write_text("add_newline = false")
    call = [str(profile)] + (["-d"] if dry_run else [])

    result = run_cli(cli, ["link", *call], cwd=root, env={"HOME": str(home)})

    assert result.returncode == 0, result.stderr
    assert config.is_dir() and not config.is_symlink()
    assert (config / "nvim").is_symlink() != dry_run
    assert (config / "starship.toml").is_symlink() != dry_run
    assert existing.read_text() == "local state"

    run_cli(cli, ["link", str(profile)], cwd=root, env={"HOME": str(home)})
    result = run_cli(cli, ["unlink", *call], cwd=root, env={"HOME": str(home)})

    assert result.returncode == 0, result.stderr
    assert (config / "nvim").is_symlink() == dry_run
    assert existing.read_text() == "local state"
