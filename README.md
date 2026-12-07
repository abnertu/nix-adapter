# nix-adapter

Typed Python primitives for adapters that reconcile live host state with a manifest that Nix evaluated.

[![Validate](https://github.com/abnertu/nix-adapter/actions/workflows/validate-library.yml/badge.svg?branch=main)](https://github.com/abnertu/nix-adapter/actions/workflows/validate-library.yml?query=branch%3Amain) [![Python](https://img.shields.io/badge/dynamic/toml?url=https%3A%2F%2Fraw.githubusercontent.com%2Fabnertu%2Fnix-adapter%2Fmain%2Fpyproject.toml&query=%24.project%5B%27requires-python%27%5D&label=Python&logo=python&logoColor=white&color=3776AB)](https://www.python.org/)

![Show the adapter and its manifest, plan one change, converge, then plan no change](docs/assets/demo.gif)

Recorded at real speed as root in a disposable container. The adapter is the example below.
See the [recording sources](docs/assets/demo/README.md).

## What it does

- An adapter reads the manifest and checks the host. It changes only what differs.
- `plan` lists each change before `converge` makes it.
- Each conflict stops the adapter with a diagnostic that names the path, the unit, the command or the key.
- File writes are atomic and safe against symlinks. Command output passes through redaction.
- The adapter owns all policy. The library has no default host path.

## Install

Requirements: Nix with flakes, or Python 3.13 or later with `rich`.

Add the flake input and use its Python environment:

```nix
{
  inputs.nix-adapter.url = "github:abnertu/nix-adapter";

  outputs = { nix-adapter, ... }: {
    # Python 3 with nix-adapter on its path:
    # nix-adapter.packages.x86_64-linux.adapterPython
  };
}
```

Without Nix, install it with pip. Append `@vX.Y.Z` to the URL to select a release:

```bash
pip install git+https://github.com/abnertu/nix-adapter
```

## Usage

Subclass `BaseAdapter`, and start it with `run_adapter_cli`:

```python
from collections.abc import Mapping

from nix_adapter import AdapterContext, BaseAdapter, Change, run_adapter_cli


class Motd(BaseAdapter[Mapping[str, object]]):
    def plan(self) -> list[Change]:
        return [self.plan_file("/etc/motd", str(self.desired["text"]))]

    def converge(self) -> None:
        self.files.write("/etc/motd", str(self.desired["text"]))


def load(manifest: Mapping[str, object], context: AdapterContext) -> Motd:
    return Motd(manifest, context=context)


raise SystemExit(run_adapter_cli(load, "Motd"))
```

Write the manifest, a file that holds one JSON object:

```json
{"text": "Managed by nix-adapter.\n"}
```

Run the adapter as root with the manifest file and a phase:

```bash
python motd.py manifest.json plan --color
python motd.py manifest.json converge --verbose
```

The phases are `preflight`, `plan` and `converge`. An adapter can add `purge` (the `Purgeable` protocol) and named phases (the `ExtraPhases` protocol).

| Exit status | Meaning |
| --- | --- |
| 0 | The phase completed. |
| 1 | A conflict or a failure. The diagnostic is on stderr, or on stdout as a `!` plan line. |
| 20 | An optional adapter is not ready, because its preparation never completed. |

## Documentation

| Document | Content |
| --- | --- |
| [API](docs/api.md) | The modules, the errors, the subordinate ID helpers, adapter tests and the ownership boundary |
| [Releases](docs/releases.md) | The validation gate of the release workflow |
| [Demo recording](docs/assets/demo/README.md) | The recorder of the README GIF and its gates |

## License

[MIT](LICENSE)
