#!/usr/bin/env python3
"""
Manage links to dotfiles.
"""

__all__ = ["dot", "dot_from_args"]

import os
import sys
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from shutil import copymode
from string import Template


def __dir__():
    return __all__


# --- output -----------------------------------------------------------------

RESET = "\x1b[0m"
STYLES = {
    "info": "\x1b[90m",  # dark gray
    "warning": "\x1b[33m",  # yellow
    "error": "\x1b[31m",  # red
}


def style(msg, level):
    return f"{STYLES[level]}{msg}{RESET}"


class Printer:
    """
    Emit styled messages to stderr and count warnings.

    Info messages show the plan and are only emitted during a dry run;
    warnings and errors are always emitted.
    """

    def __init__(self, dry_run=False):
        self.dry_run = dry_run
        self.warnings = 0

    def info(self, msg):
        if self.dry_run:
            print(style(msg, "info"), file=sys.stderr)

    def warning(self, msg):
        self.warnings += 1
        print(style(msg, "warning"), file=sys.stderr)

    def error(self, msg):
        print(style(msg, "error"), file=sys.stderr)


# --- operations -------------------------------------------------------------


def unset_variables(text):
    """Return the names of variables a template uses that are not set in the environment."""
    names = []
    for match in Template.pattern.finditer(text):
        name = match.group("named") or match.group("braced")
        if name and name not in os.environ and name not in names:
            names.append(name)
    return names


def render(template, rendered, printer, apply):
    """Render a template."""
    if rendered.is_symlink():
        printer.warning(f"File {rendered} exists but is a link.")
        return
    if rendered.is_dir():
        printer.warning(f"File {rendered} exists but is a directory.")
        return
    text = template.read_text(encoding="utf-8")
    if missing := unset_variables(text):
        printer.warning(f"Template {template} uses unset variables {', '.join(missing)}.")
        return
    content = Template(text).safe_substitute(os.environ)
    if not rendered.exists():
        printer.info(f"File {rendered} will be created.")
    elif rendered.read_text(encoding="utf-8") != content or rendered.stat().st_mode != template.stat().st_mode:
        printer.info(f"File {rendered} will be updated.")
    else:
        printer.info(f"File {rendered} is up to date.")
        return
    if apply:
        rendered.touch()
        copymode(template, rendered)
        rendered.write_text(content, encoding="utf-8")


def owned(source, target, printer):
    if not target.is_symlink():
        printer.warning(f"File {target} exists but is not a link.")
    elif target.resolve() != source.resolve():
        printer.warning(f"File {target} exists and points to {target.readlink()} instead of {source}.")
    else:
        return True
    return False


def descends(source, target):
    """Whether 'target' is a real directory to enter rather than a path to link."""
    return source.is_dir() and target.is_dir() and not target.is_symlink()


def link(source, target, printer, apply, claims):
    if descends(source, target):
        for name, nested in entries(source, printer):
            link(nested, target / name, printer, apply, claims)
        return
    claims.append(target)
    if not target.exists() and not target.is_symlink():
        printer.info(f"File {target} will be created and linked to {source}.")
        if apply:
            target.symlink_to(source)
    elif owned(source, target, printer):
        printer.info(f"File {target} links to {source} as expected.")


def unlink(source, target, printer, apply):
    if descends(source, target):
        for name, nested in entries(source, printer):
            unlink(nested, target / name, printer, apply)
    elif not target.is_symlink():
        printer.info(f"File {target} is not a link to {source}, left in place.")
    elif target.resolve() != source.resolve():
        printer.info(f"File {target} points to {target.readlink()} instead of {source}, left in place.")
    else:
        printer.info(f"File {target} will be unlinked from {source}.")
        if apply:
            target.unlink()


# --- walk + core ------------------------------------------------------------


def entries(folder, printer, top=False):
    """Yield (name, source) for each entry of a profile folder; a template yields its rendered file."""
    for path in sorted(folder.iterdir()):
        name = path.name
        if top and name.startswith("."):
            printer.info(f"File {path} ignored.")
            continue
        if name.endswith(".rendered") and path.is_file():
            continue
        if path.is_symlink() and path.with_name(f"{name}.template").is_file():
            continue  # link from a nested template's name to its rendered file
        if name.endswith(".template") and path.is_file():
            if base := name.removesuffix(".template"):
                yield base, path.with_name(f"{base}.rendered")
            continue
        yield name, path


def templates(profile, printer):
    """Yield (template, rendered, link) for each template in a profile; nested templates also get a link."""
    for path in sorted(profile.iterdir()):
        name = path.name
        if name.startswith("."):
            continue
        if name.endswith(".template") and path.is_file():
            yield path, path.with_name(name.removesuffix(".template") + ".rendered"), None
        elif path.is_dir():
            for parent, folders, files in os.walk(path):
                folders.sort()
                for file in sorted(files):
                    template = Path(parent) / file
                    if not file.endswith(".template") or not template.is_file():
                        continue
                    if not (base := file.removesuffix(".template")):
                        printer.warning(f"Template file {template} yields an empty link name.")
                        continue
                    yield template, template.with_name(f"{base}.rendered"), template.with_name(base)


def link_all(profile, home, printer, apply, claims):
    """Link dotfiles to files in given profile directories."""
    for template, rendered, nested in templates(profile, printer):
        render(template, rendered, printer, apply)
        if nested:
            link(rendered, nested, printer, apply, [])
    for name, source in entries(profile, printer, top=True):
        link(source, home / f".{name}", printer, apply, claims)


def unlink_all(profile, home, printer, apply, claims):
    """Unlink dotfiles linked to files in given profile directories."""
    for name, source in entries(profile, printer, top=True):
        unlink(source, home / f".{name}", printer, apply)


def dot(command, profiles, dry_run=False, home="~"):
    printer = Printer(dry_run=dry_run)

    home = Path(home).expanduser().resolve()
    if not home.is_dir():
        printer.warning(f"Folder {home} does not exist.")
        profiles = []
    resolved = []
    for p in profiles:
        profile = Path(p).expanduser().resolve()
        if not profile.is_dir():
            printer.warning(f"Profile {profile} does not exist.")
        resolved.append(profile)

    for apply in [False] if dry_run else [False, True]:
        claims = []
        if not printer.warnings:
            for profile in resolved:
                COMMANDS[command](profile, home, printer, apply, claims)
        for target, count in Counter(claims).items():
            if count > 1:
                printer.warning(f"More than one profile modifies file {target}.")
        if printer.warnings:
            printer.error("Error: There were conflicts. Exiting without changing dotfiles.")
            raise SystemExit(1)


# --- CLI --------------------------------------------------------------------

COMMANDS = {
    "link": link_all,
    "unlink": unlink_all,
}


def dot_from_args(*, prog="dot.py"):
    parser = ArgumentParser(prog=prog, description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for cmd, fn in COMMANDS.items():
        sp = subparsers.add_parser(cmd, description=fn.__doc__)
        sp.add_argument("profiles", nargs="+", help="profile directories to process")
        sp.add_argument("-d", "--dry-run", action="store_true", help="show the plan without applying it")
    dot(**vars(parser.parse_args()))


if __name__ == "__main__":
    dot_from_args(prog="dot")
