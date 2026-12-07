# API

Import each public name from the package `nix_adapter`. The [README](../README.md) shows a complete adapter.

## Modules

| Module | Provides |
| --- | --- |
| `base` | `BaseAdapter[M]`: manifest access, files, commands, unit convergence, `plan_file` and `plan_unit` |
| `service` | `BaseServiceAdapter`: one service with its account and unit files |
| `cli` | `run_adapter_cli` and the `Adapter`, `Purgeable` and `ExtraPhases` protocols |
| `context` | `AdapterContext`: the `--verbose` and `--color` settings of one invocation |
| `files` | `Files`: owned paths, atomic text, byte and symlink writes, pending markers, drop-in checks and config parsers |
| `io` | Atomic, symlink-safe file operations |
| `native` | `Native`: a command runner that keeps stdout, stderr and timeout output, with redaction |
| `systemd` | `Systemd`: unit inspection and control |
| `system` | Hostname, timezone, NTP, discard support and subordinate ID ranges |
| `plan` | `Change` and `render`: plan lines with `= ~ + ! -` markers |
| `progress` | `Progress`: a task display that yields the terminal to command output |
| `lock` | `operation_lock`: an exclusive lock around one operation |
| `manifest` | `validate`: check manifest keys against a `TypedDict` |
| `testing` | `FakeNative` and `FakeProcess` for adapter tests |
| `toml` | `parse_toml` and `dump_toml` |

## Errors

An error that needs an operator decision raises `Conflict`.
An optional feature without completed preparation raises `NotReady`.
`run_adapter_cli` maps `Conflict` to exit status 1 and `NotReady` to exit status 20.

## Pending markers

A pending marker records that an action started, so a later run can finish it after a failure.

- Set `pending_template` on the adapter class. It is a host path that contains `{action}`.
- `BaseAdapter.write(path, text, action)` records the marker of `action` before it replaces the file.
- `files.pending(action)` reports whether the marker exists.
- Call `files.clear(action)` after the action ends.

## Subordinate ID ranges

`inspect_subordinate_range(path, user, desired)` reports whether one public sub-ID allocation matches without changing files.
`ensure_subordinate_range` uses the same validation before writing.
`subordinate_allocation(path, user)` returns the account's one allocation, or None, without changing files.
`remove_subordinate_range(path, user, desired)` removes the matching allocation and returns whether the file changed.
It refuses a drifted allocation. Removing the last allocation leaves an empty file.
Pass known numeric owner IDs through `aliases=("1001",)` to all four helpers.
All four helpers treat the named owner and those explicit aliases as one account.
A healthy numeric allocation keeps its original owner field.
All four helpers reject unsafe paths, malformed ranges, overlapping allocations, and multiple allocations for the managed account.
`ensure_subordinate_range` and `inspect_subordinate_range` also reject a desired range that overlaps another account.
Disjoint allocations for other accounts remain valid.
Ranges use canonical decimal positive IDs and counts, ending at or below 4,294,967,294.
Allocation records contain fewer than 1,024 UTF-8 bytes before LF.

## Testing adapters

`FakeNative` records commands and returns configured `FakeProcess` responses without executing native commands.
Its `run` method accepts positional command arguments and the keyword `check`.
Checked failures raise `Conflict` with redacted command output.
Use `check=False` to inspect a failed response.
Test real subprocess diagnostics with `Native` and a patched `subprocess.run`.

When upgrading from 0.7.x, update adapter tests for the fake's API.
Remove the previously ignored `env`, `timeout`, and other keyword arguments from fake calls.
Replace `allow_failure=True` with `check=False`.
Catch `Conflict` instead of `CalledProcessError` for checked fake failures.

## Ownership

nix-adapter does the mechanics: safe file replacement, command execution, diagnostics, plan output and the CLI phases.

The adapter that uses it owns all policy:

- each host path, marker name, drop-in name and lock path;
- the desired content of each file;
- each secret value that `Native` must redact.
