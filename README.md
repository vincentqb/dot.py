# dot.py

Manage dotfiles as symbolic links into profile directories. One Python 3.10+ file, no dependencies.

```sh
uv tool install dot.py
dot.py link ~/dotfiles/default
dot.py unlink ~/dotfiles/default
```

A profile's top-level entries are linked into your home directory with a leading `.`: `config` becomes `~/.config`, or, if `~/.config` is already a real directory, the entries of `config` are linked inside it. `NAME.template` is rendered to `NAME.rendered` from environment variables and linked as `NAME`. Any conflict, including an unset variable, changes nothing. `-d` shows the plan.
