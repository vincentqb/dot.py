# dot.py

**dot.py** is a minimalist one-file python script for managing dotfiles via symbolic links. Inspired by [bashdot](https://github.com/bashdot/bashdot), it supports multiple profiles and customizable file templates with variables. No external dependencies, just **python 3.10+**.

## Example Quick Start

1. Download [dot.py](https://raw.githubusercontent.com/vincentqb/dot.py/main/dot.py) to `~/dot.py` and read its help

   ```sh
   python3 ~/dot.py -h
   ```

1. Suppose you have a folder called `~/dotfiles/default/` containing `~/dotfiles/default/config/nvim/` and `~/dotfiles/default/netrc.template`, and you want them linked as `~/.config/nvim` and `~/.netrc`. Suppose also that `~/dotfiles/default/netrc.template` contains

   ```
   machine github.com
   login vincentqb
   password $GITHUB
   ```

1. Run

   ```sh
   GITHUB=some_api_key python3 ~/dot.py link ~/dotfiles/default
   ```

1. You now have `~/.netrc` and `~/.config/nvim` linked to `~/dotfiles/default/netrc.rendered` and `~/dotfiles/default/config/nvim`. Moreover, `~/dotfiles/default/netrc.rendered` contains

   ```
   machine github.com
   login vincentqb
   password some_api_key
   ```

## How it works

`dot.py link PROFILE...` walks each profile and, for each entry, looks at the matching path in your home directory, with a `.` prepended at the top level:

- absent: link it to the profile, so a linked directory receives the files apps write there;
- already a link to the profile: nothing to do;
- a real directory, and the entry is a directory too: go inside and repeat;
- anything else: conflict.

`dot.py unlink PROFILE...` walks the same way and removes only links to the profile, leaving everything else in place.

A file named `NAME.template` at any depth is rendered to `NAME.rendered`, substituting environment variables, and linked as `NAME`. A variable that is not set is a conflict, so a rendered file is never overwritten with a missing secret.

All profiles are planned together. Two profiles claiming the same path is a conflict. If there is any conflict, nothing is changed. Pass `-d` to show the plan without applying it.

## Development

For linting, building and testing, see the [workflow](https://github.com/vincentqb/dot.py/blob/main/.github/workflows/python-app.yml).

![Test](https://github.com/vincentqb/dot.py/actions/workflows/python-app.yml/badge.svg)
