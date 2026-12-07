# pyright: strict
"""Record the demo GIF as root in a disposable container, from a pushed commit."""

from __future__ import annotations

import argparse
import json
import os
import pwd
import re
import shlex
import shutil
import socket
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

MEDIA = Path(__file__).resolve().parent
ASSETS = MEDIA.parent
REPO = MEDIA.parents[2]
SOURCES = ("motd.py", "manifest.json")

IMAGE = "docker.io/archlinux/archlinux:latest"
CONTAINER = "nix-adapter-demo"
ENTER = """Type 'source "$NIX_ADAPTER_DEMO_ENTER"'"""
TYPED = re.compile(r'Type "(.*)"')
EXAMPLE = re.compile(r"^```python\n(.*?)^```$", re.DOTALL | re.MULTILINE)
WIDTH, HEIGHT = 1200, 600
SECONDS, SIZE = 20, 1_000_000
# A small palette drops the plan colors, which cover few pixels.
GIF_FILTER = (
    "fps=8,split[a][b];[a]palettegen=max_colors=256:stats_mode=full[p];"
    "[b][p]paletteuse=dither=none:diff_mode=rectangle"
)

# Session shell of the tape: the prompt, the Python of the flake and one status
# line for each command.
RC = """PS1='$ '
unset HISTFILE
export PATH={python}/bin:$PATH
PROMPT_COMMAND='s=$?; printf "%s\\t%s\\n" "$s" \
"$(HISTTIMEFORMAT= history 1 | sed "s/^ *[0-9]* *//")" >>/rec/status'
cd /demo
"""


class Rejected(Exception):
    """A gate refused the recording; nothing is published."""


@dataclass(frozen=True)
class Beat:
    """One typed command and what its output must hold."""

    command: str
    # Lines that the output holds, in this order.
    shows: tuple[str, ...] = ()
    # The exact `+` and `~` lines of a plan. None: the beat is no plan.
    changes: tuple[str, ...] | None = None


def story() -> tuple[Beat, ...]:
    """The commands of demo.tape, with the output that each must show."""
    sources = "".join((MEDIA / name).read_text() for name in SOURCES)
    text = str(json.loads((MEDIA / "manifest.json").read_text())["text"])
    plan = "python motd.py manifest.json plan --color"
    return (
        Beat(
            "cat motd.py manifest.json",
            shows=tuple(line.strip() for line in sources.splitlines() if line.strip()),
        ),
        Beat(plan, shows=("Motd plan: 1 changes.",), changes=("+ /etc/motd",)),
        Beat("python motd.py manifest.json converge"),
        Beat(plan, shows=("= /etc/motd", "Motd plan: 0 changes."), changes=()),
        Beat("cat /etc/motd", shows=tuple(text.splitlines())),
    )


def run(
    *command: str,
    stdin: str | None = None,
    capture: bool = False,
    check: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run one command; its output goes to the terminal unless captured."""
    return subprocess.run(
        command,
        input=stdin,
        stdin=subprocess.DEVNULL if stdin is None else None,
        stdout=subprocess.PIPE if capture else None,
        text=True,
        check=check,
        env=env,
        timeout=1800,
    )


def git(*arguments: str) -> str:
    """The output of a Git command in this repository."""
    return run("git", "-C", str(REPO), *arguments, capture=True).stdout


def typed_commands(tape: str) -> list[str]:
    """The visible commands of a tape, all typed inside the container.

    The first typed line must be the hidden line that enters the container.
    The only other hidden line is `clear`.
    """
    hidden, entered, commands = False, False, list[str]()
    for line in tape.splitlines():
        if line in ("Hide", "Show"):
            hidden = line == "Hide"
        elif line.startswith("Type"):
            match = TYPED.fullmatch(line)
            if not entered:
                if line != ENTER or not hidden:
                    raise Rejected("The tape must enter the container first, hidden")
                entered = True
            elif match is None or hidden != (match[1] == "clear"):
                raise Rejected(f"Unsupported typed text in the tape: {line}")
            elif not hidden:
                commands.append(match[1])
    return commands


def check_sources(beats: tuple[Beat, ...]) -> None:
    """Reject a tape that types anything but its story, or a second example."""
    tape = (MEDIA / "demo.tape").read_text()
    if typed_commands(tape) != [beat.command for beat in beats]:
        raise Rejected("demo.tape differs from its story")
    example = EXAMPLE.search((REPO / "README.md").read_text())
    if example is None or example[1] != (MEDIA / "motd.py").read_text():
        raise Rejected("The README example differs from motd.py")


def source_commit(rehearse: bool) -> str:
    """The commit to record: a clean tree whose HEAD is on origin/main."""
    if git("status", "--porcelain").strip():
        raise Rejected("The worktree is dirty; commit first")
    ancestor = ("merge-base", "--is-ancestor", "HEAD", "origin/main")
    pushed = run("git", "-C", str(REPO), *ancestor, capture=True, check=False)
    if pushed.returncode != 0 and not rehearse:
        raise Rejected("HEAD is not on origin/main; push the recorder first")
    return git("rev-parse", "HEAD").strip()


def build_python(sha: str) -> tuple[str, list[str]]:
    """Build `adapterPython` of the recorded commit; return it and its closure."""
    flake = f"git+file://{REPO}?rev={sha}#adapterPython"
    build = ("nix", "build", "--no-link", "--print-out-paths", flake)
    python = run(*build, capture=True).stdout.strip()
    closure = run("nix", "path-info", "--recursive", python, capture=True).stdout
    return python, closure.split()


def start(sha: str, rec: Path) -> None:
    """Start a container that holds the Python closure and the two sources."""
    python, closure = build_python(sha)
    (rec / "rc").write_text(RC.format(python=python))
    run("podman", "rm", "-f", "-t", "0", CONTAINER, capture=True, check=False)
    mounts = [f"--volume={path}:{path}:ro" for path in closure]
    run(
        *("podman", "run", "-d", "--name", CONTAINER, "--hostname", "demo"),
        *("--network", "none", f"--volume={rec}:/rec"),
        *mounts,
        *(IMAGE, "sleep", "infinity"),
        capture=True,
    )
    run("podman", "exec", CONTAINER, "mkdir", "/demo")
    for name in SOURCES:
        text = git("show", f"{sha}:{(MEDIA / name).relative_to(REPO)}")
        target = ("podman", "exec", "-i", CONTAINER, "tee", f"/demo/{name}")
        run(*target, stdin=text, capture=True)


def render(work: Path) -> Path:
    """Run the tape in VHS and reduce its GIF to 8 frames each second."""
    # VHS builds its GIF from exact frames. A video adds noise that defeats
    # the GIF compression.
    frames, gif = work / "demo.vhs.gif", work / "demo.gif"
    tape = work / "demo.tape"
    tape.write_text(f'Output "{frames}"\n{(MEDIA / "demo.tape").read_text()}')
    session = work / "session.sh"
    enter_container = ("podman", "exec", "-it", "-e", "TERM=xterm-256color")
    session.write_text(
        shlex.join([*enter_container, CONTAINER, "bash", "--rcfile", "/rec/rc"]) + "\n"
    )
    enter = work / "enter.sh"
    # `script` writes its command into the transcript, so the command names no path.
    enter.write_text(
        "script --quiet --flush --append"
        """ --command 'sh "$NIX_ADAPTER_DEMO_SESSION"' """
        f"{shlex.quote(str(work / 'transcript'))}\n"
    )
    environment = dict(
        os.environ,
        NIX_ADAPTER_DEMO_ENTER=str(enter),
        NIX_ADAPTER_DEMO_SESSION=str(session),
    )
    run("vhs", "--quiet", str(tape), env=environment)
    reduce = ("-filter_complex", GIF_FILTER, str(gif))
    run("ffmpeg", "-v", "error", "-y", "-i", str(frames), *reduce)
    return gif


def clean(raw: str) -> str:
    """A transcript as the terminal showed it at last, without controls."""
    raw = re.sub(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)", "", raw)
    raw = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw)
    raw = re.sub(r"\x1b[()][0-9A-Za-z]|\x1b[=>78]|\x00", "", raw)
    lines = list[str]()
    for line in raw.replace("\r\n", "\n").split("\n"):
        parts = [part for part in line.split("\r") if part.strip()]
        lines.append(parts[-1].rstrip() if parts else "")
    return "\n".join(lines)


def identifiers(text: str, account: str, hostname: str) -> list[str]:
    """Each maintainer identifier that a cleaned transcript holds."""
    patterns = [
        "-dirty",
        rf"/home/{re.escape(account)}\b",
        rf"C:\\Users\\{re.escape(account)}\b",
        rf"\b{re.escape(account)}@",
        rf"@{re.escape(hostname)}\b",
        r"\b(?!git@)[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b",
    ]
    found = list[str]()
    for pattern in patterns:
        found += [match[0] for match in re.finditer(pattern, text, re.IGNORECASE)]
    return found


def check_statuses(status: str, beats: tuple[Beat, ...]) -> None:
    """Accept only status 0 for each typed command."""
    recorded = [line.split("\t", 1) for line in status.splitlines()]
    # The first prompt of a session writes a line without a command.
    ran = [
        (command, code) for code, command in recorded if command not in ("", "clear")
    ]
    if [command for command, _ in ran] != [beat.command for beat in beats]:
        raise Rejected("The recorded commands differ from the tape")
    for command, code in ran:
        if code != "0":
            raise Rejected(f"`{command}` ended with status {code}")


def check_story(text: str, beats: tuple[Beat, ...]) -> None:
    """Accept only a transcript that holds each beat with its output."""
    outputs = list[tuple[str, list[str]]]()
    for line in text.splitlines():
        if line.startswith("$ ") and line != "$ clear":
            outputs.append((line[2:], []))
        elif outputs:
            outputs[-1][1].append(line.strip())
    if [command for command, _ in outputs] != [beat.command for beat in beats]:
        raise Rejected("The transcript commands differ from the tape")
    for (command, lines), beat in zip(outputs, beats, strict=True):
        rest = iter(lines)
        if not all(shown in rest for shown in beat.shows):
            raise Rejected(f"`{command}` did not show its expected output")
        changes = tuple(line for line in lines if re.match(r"[+~] ", line))
        if beat.changes is not None and changes != beat.changes:
            raise Rejected(f"`{command}` listed other changes: {changes}")


def check_budget(gif: Path) -> str:
    """Reject a GIF outside its size, duration or byte budget."""
    entries = "stream=width,height:format=duration,size"
    probe = ("ffprobe", "-v", "error", "-show_entries", entries, "-of", "json")
    data = json.loads(run(*probe, str(gif), capture=True).stdout)
    width, height = data["streams"][0]["width"], data["streams"][0]["height"]
    seconds, size = float(data["format"]["duration"]), int(data["format"]["size"])
    summary = f"demo.gif: {width}x{height}, {seconds:.1f} s, {size} bytes"
    if (width, height) != (WIDTH, HEIGHT):
        raise Rejected(f"{summary}; expected {WIDTH}x{HEIGHT}")
    if seconds > SECONDS or size > SIZE:
        raise Rejected(f"{summary}; the budget is {SECONDS} s and {SIZE} bytes")
    return summary


def record(work: Path, sha: str) -> Path:
    """Start a new container, run the tape in it and remove it."""
    rec = work / "rec"
    rec.mkdir()
    try:
        start(sha, rec)
        return render(work)
    finally:
        run("podman", "rm", "-f", "-t", "0", CONTAINER, capture=True, check=False)


def check_recording(work: Path, gif: Path, beats: tuple[Beat, ...]) -> None:
    """Run the status, story, identifier and budget gates on one run."""
    text = clean((work / "transcript").read_text(errors="replace"))
    check_statuses((work / "rec/status").read_text(), beats)
    check_story(text, beats)
    account = pwd.getpwuid(os.getuid()).pw_name
    if identifiers(text, account, socket.gethostname()):
        raise Rejected("A maintainer identifier reached the transcript")
    print(check_budget(gif))


def keep(work: Path, out: Path) -> None:
    """Copy the GIF, the transcript and the status file of a run."""
    out.mkdir(parents=True, exist_ok=True)
    for name in ("demo.gif", "transcript", "rec/status"):
        if (work / name).is_file():
            shutil.copyfile(work / name, out / Path(name).name)


def parse_args() -> tuple[Path | None, bool]:
    """Parse the options and require each host tool."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, help="keep the GIF, the transcript and the status file"
    )
    parser.add_argument(
        "--rehearse",
        action="store_true",
        help="record an unpushed commit into --out; publish nothing",
    )
    args = parser.parse_args()
    out: Path | None = args.out
    rehearse: bool = args.rehearse
    if rehearse and out is None:
        parser.error("--rehearse needs --out")
    for tool in ("git", "nix", "podman", "script", "vhs", "ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            parser.error(f"{tool} is not on PATH")
    return out, rehearse


def main() -> None:
    """Record the GIF and publish it only after every gate passes."""
    out, rehearse = parse_args()
    beats = story()
    check_sources(beats)
    sha = source_commit(rehearse)
    with tempfile.TemporaryDirectory(prefix="nix-adapter-demo-") as directory:
        work = Path(directory)
        try:
            gif = record(work, sha)
            check_recording(work, gif, beats)
        finally:
            if out is not None:
                keep(work, out)
        if not rehearse:
            shutil.copyfile(gif, ASSETS / "demo.gif")
    if rehearse:
        print(f"Rehearsed commit {sha}; nothing published")
    else:
        print(f"Recorded from commit {sha}. Inspect the frames before committing")


if __name__ == "__main__":
    try:
        main()
    except Rejected as rejected:
        raise SystemExit(f"{rejected}; nothing published") from None
    except subprocess.CalledProcessError as failed:
        command = shlex.join(str(part) for part in failed.cmd)
        raise SystemExit(f"{command} failed; nothing published") from None
