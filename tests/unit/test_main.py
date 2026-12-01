import sys

import pytest
from conftest import set_env

# Workaround in WSL to drop paths with bin causing circular dependency
sys.path = [p for p in sys.path if not p.endswith("bin")]

from dot import dot  # noqa


@pytest.mark.parametrize("command", ["link", "unlink"])
@pytest.mark.parametrize("home_folder", ["home", "not_a_home"])
@pytest.mark.parametrize("dry_run", [False, True])
def test_system_exit(root, command, home_folder, dry_run, capsys):
    home = root / home_folder
    profile = root / "not_a_profile"

    with pytest.raises(SystemExit):
        dot(
            command=command,
            home=str(home),
            profiles=[str(profile)],
            dry_run=dry_run,
        )

    err = capsys.readouterr().err.splitlines()
    assert len(err) == 2  # TODO may wish to also show profile warnings
    assert err[0].startswith("\x1b[33m") and err[0].endswith("\x1b[0m")  # warning (yellow)
    assert "does not exist" in err[0]
    assert err[1].startswith("\x1b[31mError:") and err[1].endswith("\x1b[0m")  # error (red)
    assert home.is_dir() != (home_folder != "home")
    assert not profile.is_dir()


def test_link_unlink_profile(root, capsys):
    home = root / "home"
    profile = root / "default"
    candidate = profile / "bashrc"

    candidate.parent.mkdir(parents=True)
    with open(candidate, "w") as fp:
        fp.write("set -o vi")

    dot(command="link", home=str(home), profiles=[str(profile)], dry_run=True)
    assert not (home / ".bashrc").is_symlink()

    dot(command="link", home=str(home), profiles=[str(profile)], dry_run=False)
    assert (home / ".bashrc").is_symlink()
    capsys.readouterr()  # drain

    # Re-linking an already-correct link with neither flag set: no output
    dot(command="link", home=str(home), profiles=[str(profile)], dry_run=False)
    assert capsys.readouterr().err == ""

    # dry_run=True surfaces info (the plan)
    dot(command="link", home=str(home), profiles=[str(profile)], dry_run=True)
    assert "links to" in capsys.readouterr().err

    dot(command="unlink", home=str(home), profiles=[str(profile)], dry_run=True)
    assert (home / ".bashrc").is_symlink()

    dot(command="unlink", home=str(home), profiles=[str(profile)], dry_run=False)
    assert not (home / ".bashrc").is_symlink()


def test_link_unlink_template_nested(root):
    home = root / "home"
    profile = root / "default"
    target = home / ".folder"
    candidate = profile / "folder" / "env.template"

    candidate.parent.mkdir(parents=True)
    with open(candidate, "w") as fp:
        fp.write("export APP_SECRET_KEY=$APP_SECRET_KEY")

    with set_env(APP_SECRET_KEY="abc123"):
        dot(command="link", home=str(home), profiles=[str(profile)], dry_run=True)
        assert not (candidate.parent / "env.rendered").exists()
        assert not (candidate.parent / "env").exists()
        assert not (target / "env.rendered").exists()
        assert not (target / "env").exists()

        dot(command="link", home=str(home), profiles=[str(profile)], dry_run=False)
        assert (candidate.parent / "env.rendered").exists()
        assert (candidate.parent / "env").exists()
        assert (target / "env.rendered").exists()
        assert (target / "env").exists()

    with open(target / "env", "r") as fp:
        assert fp.read() == "export APP_SECRET_KEY=abc123"

    dot(command="unlink", home=str(home), profiles=[str(profile)], dry_run=True)
    assert (candidate.parent / "env").exists()
    assert (target / "env").exists()

    with open(target / "env", "r") as fp:
        assert fp.read() == "export APP_SECRET_KEY=abc123"

    dot(command="unlink", home=str(home), profiles=[str(profile)], dry_run=False)
    assert (candidate.parent / "env").exists()
    assert not (target / "env").exists()


def test_link_unlink_template(root):
    home = target = root / "home"
    profile = root / "default"
    candidate = profile / "env.template"

    candidate.parent.mkdir(parents=True)
    with open(candidate, "w") as fp:
        fp.write("export APP_SECRET_KEY=$APP_SECRET_KEY")

    with set_env(APP_SECRET_KEY="abc123"):
        dot(command="link", home=str(home), profiles=[str(profile)], dry_run=True)
        assert not (profile / "env.rendered").exists()
        assert not (target / ".env.rendered").exists()
        assert not (target / ".env").is_symlink()

        dot(command="link", home=str(home), profiles=[str(profile)], dry_run=False)
        assert (profile / "env.rendered").exists()
        assert not (target / ".env.rendered").exists()
        assert (target / ".env").is_symlink()

    with open(target / ".env", "r") as fp:
        assert fp.read() == "export APP_SECRET_KEY=abc123"

    dot(command="unlink", home=str(home), profiles=[str(profile)], dry_run=True)
    assert (profile / "env.rendered").exists()
    assert not (target / ".env.rendered").exists()
    assert (target / ".env").is_symlink()

    with open(target / ".env", "r") as fp:
        assert fp.read() == "export APP_SECRET_KEY=abc123"

    dot(command="unlink", home=str(home), profiles=[str(profile)], dry_run=False)
    assert (profile / "env.rendered").exists()
    assert not (target / ".env.rendered").exists()
    assert not (target / ".env").is_symlink()


def test_link_rendered_folder(root):
    home = root / "home"
    profile = root / "default"
    candidate = profile / "folder.rendered" / "config"

    candidate.parent.mkdir(parents=True)
    with open(candidate, "w") as fp:
        fp.write("set -o vi")

    dot(command="link", home=str(home), profiles=[str(profile)], dry_run=True)
    assert not (home / ".folder.rendered").is_symlink()

    dot(command="link", home=str(home), profiles=[str(profile)], dry_run=False)
    assert (home / ".folder.rendered").is_symlink()


def test_link_template_folder(root):
    home = root / "home"
    profile = root / "default"
    candidate = profile / "folder.template" / "config"

    candidate.parent.mkdir(parents=True)
    with open(candidate, "w") as fp:
        fp.write("set -o vi")

    dot(command="link", home=str(home), profiles=[str(profile)], dry_run=True)
    assert not (profile / "folder.rendered").exists()
    assert not (home / ".folder.template").is_symlink()

    dot(command="link", home=str(home), profiles=[str(profile)], dry_run=False)
    assert not (profile / "folder.rendered").exists()
    assert (home / ".folder.template").is_symlink()


@pytest.mark.parametrize(
    "home_arg,cwd_name",
    [("~", ""), ("~/", ""), ("home", ""), ("home/", ""), (".", "home"), ("./", "home")],
)
def test_home_path(root, home_arg, cwd_name, monkeypatch):
    home = root / "home"
    profile = root / "default"
    profile.mkdir()
    source = profile / "bashrc"
    source.write_text("set -o vi")
    monkeypatch.chdir(root / cwd_name)
    link_name = ".bashrc"

    with set_env(HOME=str(home)):
        dot(command="link", home=home_arg, profiles=[str(profile)], dry_run=False)
        assert (home / link_name).readlink() == source
        assert list(home.iterdir()) == [home / link_name]

        dot(command="unlink", home=home_arg, profiles=[str(profile)], dry_run=False)
        assert list(home.iterdir()) == []


def test_top_level_hidden_entries_are_ignored(root):
    home = root / "home"
    profile = root / "default"
    (profile / ".config").mkdir(parents=True)
    (profile / ".config" / "settings.template").write_text("ignored")
    (profile / ".git").mkdir()
    for name in [".bashrc", ".gitignore", ".env.template", ".template", "env.rendered"]:
        (profile / name).write_text("ignored")
    source = profile / "bashrc"
    source.write_text("set -o vi")

    dot(command="link", home=str(home), profiles=[str(profile)], dry_run=False)

    assert list(home.iterdir()) == [home / ".bashrc"]
    assert (home / ".bashrc").readlink() == source
    assert not (profile / ".env.rendered").exists()
    assert not (profile / ".rendered").exists()
    assert not (profile / ".config" / "settings.rendered").exists()

    existing = home / "..config"
    existing.symlink_to(profile / ".config", target_is_directory=True)

    dot(command="unlink", home=str(home), profiles=[str(profile)], dry_run=False)

    assert list(home.iterdir()) == [existing]
    assert existing.readlink() == profile / ".config"


@pytest.mark.parametrize("command", ["link", "unlink"])
def test_rerun_is_noop(root, capsys, command):
    home = root / "home"
    profile = root / "default"
    (profile / "folder").mkdir(parents=True)
    (profile / "bashrc").write_text("set -o vi")
    (profile / "env.template").write_text("export A=1")
    (profile / "folder" / "env.template").write_text("export A=1")
    args = {"home": str(home), "profiles": [str(profile)]}

    dot(command="link", dry_run=False, **args)
    dot(command=command, dry_run=False, **args)
    capsys.readouterr()
    dot(command=command, dry_run=True, **args)

    lines = capsys.readouterr().err.splitlines()
    subjects = [line.split()[1] for line in lines]
    assert len(subjects) == len(set(subjects)), lines
    assert not [line for line in lines if " will " in line], lines


def make_profile(root, name, files):
    profile = root / name
    profile.mkdir(parents=True, exist_ok=True)
    for fname, content in files.items():
        path = profile / fname
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return profile


def snapshot(folder):
    """Map each path below 'folder' to its link target or file content."""
    out = {}
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder)
        if path.is_symlink():
            out[rel] = ("link", path.readlink())
        elif path.is_dir():
            out[rel] = ("dir",)
        else:
            out[rel] = ("file", path.read_text())
    return out


def test_template_at_any_depth(root):
    home = root / "home"
    profile = make_profile(root, "default", {"config/app/sub/env.template": "A=$A"})
    nested = profile / "config" / "app" / "sub"

    with set_env(A="1"):
        dot(command="link", home=str(home), profiles=[str(profile)])

    assert (nested / "env.rendered").read_text() == "A=1"
    assert (nested / "env").readlink() == nested / "env.rendered"
    assert (home / ".config" / "app" / "sub" / "env").read_text() == "A=1"


def test_descend_into_real_directory(root):
    home = root / "home"
    profile = make_profile(root, "default", {"config/nvim/init.lua": "x", "config/starship.toml": "y"})
    config = home / ".config"
    config.mkdir()
    (config / "unmanaged").write_text("local state")

    dot(command="link", home=str(home), profiles=[str(profile)])

    assert config.is_dir() and not config.is_symlink()
    assert (config / "nvim").readlink() == profile / "config" / "nvim"
    assert (config / "starship.toml").readlink() == profile / "config" / "starship.toml"
    assert (config / "unmanaged").read_text() == "local state"

    dot(command="unlink", home=str(home), profiles=[str(profile)])

    assert list(config.iterdir()) == [config / "unmanaged"]


def test_descend_several_levels(root):
    home = root / "home"
    profile = make_profile(root, "default", {"config/fish/config.fish": "a", "config/fish/functions/f.fish": "b"})
    fish = home / ".config" / "fish"
    fish.mkdir(parents=True)
    (fish / "fish_variables").write_text("state")

    dot(command="link", home=str(home), profiles=[str(profile)])

    assert (fish / "config.fish").readlink() == profile / "config" / "fish" / "config.fish"
    assert (fish / "functions").readlink() == profile / "config" / "fish" / "functions"
    assert (fish / "fish_variables").read_text() == "state"


def test_linked_directory_receives_new_files(root):
    home = root / "home"
    profile = make_profile(root, "default", {"config/nvim/init.lua": "x"})
    (home / ".config").mkdir()

    dot(command="link", home=str(home), profiles=[str(profile)])
    (home / ".config" / "nvim" / "new.lua").write_text("written by the app")

    assert (profile / "config" / "nvim" / "new.lua").read_text() == "written by the app"


def test_never_descends_into_symlink(root, capsys):
    home = root / "home"
    profile = make_profile(root, "default", {"config/nvim/init.lua": "x"})
    elsewhere = root / "elsewhere"
    elsewhere.mkdir()
    (home / ".config").symlink_to(elsewhere, target_is_directory=True)

    with pytest.raises(SystemExit):
        dot(command="link", home=str(home), profiles=[str(profile)])

    assert "instead of" in capsys.readouterr().err
    assert list(elsewhere.iterdir()) == []

    dot(command="unlink", home=str(home), profiles=[str(profile)])
    assert (home / ".config").readlink() == elsewhere


@pytest.mark.parametrize("dry_run", [False, True])
def test_deep_conflict_changes_nothing(root, capsys, dry_run):
    home = root / "home"
    profile = make_profile(root, "default", {"bashrc": "a", "config/nvim/init.lua": "x", "config/git/config": "y"})
    (home / ".config" / "nvim").mkdir(parents=True)
    (home / ".config" / "nvim" / "init.lua").write_text("existing")
    before = snapshot(home)

    with pytest.raises(SystemExit):
        dot(command="link", home=str(home), profiles=[str(profile)], dry_run=dry_run)

    assert "init.lua exists but is not a link" in capsys.readouterr().err
    assert snapshot(home) == before


def test_profiles_share_a_real_directory(root):
    home = root / "home"
    one = make_profile(root, "one", {"config/nvim/init.lua": "x"})
    two = make_profile(root, "two", {"config/git/config": "y"})
    (home / ".config").mkdir()

    dot(command="link", home=str(home), profiles=[str(one), str(two)])

    assert (home / ".config" / "nvim").readlink() == one / "config" / "nvim"
    assert (home / ".config" / "git").readlink() == two / "config" / "git"


def test_profiles_claim_an_absent_directory(root, capsys):
    home = root / "home"
    one = make_profile(root, "one", {"config/nvim/init.lua": "x"})
    two = make_profile(root, "two", {"config/git/config": "y"})

    with pytest.raises(SystemExit):
        dot(command="link", home=str(home), profiles=[str(one), str(two)])

    assert f"More than one profile modifies file {home / '.config'}." in capsys.readouterr().err
    assert list(home.iterdir()) == []


def test_unset_variable_is_a_conflict(root, capsys):
    home = root / "home"
    profile = make_profile(root, "default", {"netrc.template": "password $GITHUB ${OVERLEAF} $$5"})
    rendered = profile / "netrc.rendered"

    with set_env(GITHUB="a", OVERLEAF="b"):
        dot(command="link", home=str(home), profiles=[str(profile)])
    assert rendered.read_text() == "password a b $5"

    with set_env(GITHUB="c"):
        with pytest.raises(SystemExit):
            dot(command="link", home=str(home), profiles=[str(profile)])

    assert "uses unset variables OVERLEAF." in capsys.readouterr().err
    assert rendered.read_text() == "password a b $5"


def test_unlink_leaves_what_is_not_ours(root):
    home = root / "home"
    profile = make_profile(root, "default", {"bashrc": "a", "vimrc": "b", "config/nvim/init.lua": "x"})
    other = root / "other"
    other.write_text("other")
    (home / ".bashrc").write_text("mine")
    (home / ".vimrc").symlink_to(other)
    (home / ".config").mkdir()
    before = snapshot(home)

    dot(command="unlink", home=str(home), profiles=[str(profile)])

    assert snapshot(home) == before


def test_link_is_idempotent_and_unlink_undoes_it(root):
    home = root / "home"
    profile = make_profile(
        root,
        "default",
        {"bashrc": "a", "env.template": "A=1", "config/nvim/init.lua": "x", "config/app/env.template": "B=2"},
    )
    (home / ".config").mkdir()
    (home / ".config" / "unmanaged").write_text("state")
    before = snapshot(home)

    dot(command="link", home=str(home), profiles=[str(profile)])
    linked = snapshot(home)
    dot(command="link", home=str(home), profiles=[str(profile)])
    assert snapshot(home) == linked

    dot(command="unlink", home=str(home), profiles=[str(profile)])
    assert snapshot(home) == before
