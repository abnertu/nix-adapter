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
