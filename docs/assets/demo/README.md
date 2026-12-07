# Record the demo

[record.py](record.py) records the README GIF as root in a disposable Podman container.
The container is rootless. The recorder needs no sudo, and it changes no file or service of the host.

| GIF | Tape | Story |
| --- | --- | --- |
| `docs/assets/demo.gif` | [demo.tape](demo.tape) | Show the adapter and its manifest. Plan, converge and plan again. Show the file. |

The adapter is [motd.py](motd.py), the example of the main README. Its manifest is [manifest.json](manifest.json).

## Record

The host needs rootless Podman, Git, `script` from util-linux and Nix with flakes.
[VHS](https://github.com/charmbracelet/vhs) and ffmpeg come from the nixpkgs revision that `flake.lock` pins.

1. Commit the recorder, the tape, the adapter and the manifest. Push the commit to `main`.
2. Run the recorder from the repository root:

   ```bash
   nix shell --inputs-from . nixpkgs#vhs nixpkgs#ffmpeg -c python3 docs/assets/demo/record.py
   ```

3. Inspect the first, the middle and the last frame of the GIF.
4. Commit the GIF. Write `Recorded from commit <sha>.` in the commit body, with the commit that the recorder printed.

Never run the recorder automatically.

| Option | Effect |
| --- | --- |
| `--out DIR` | Also copy the GIF, the transcript and the status file to `DIR`. |
| `--rehearse` | Record a commit that is not on `origin/main` into `--out`. Publish nothing. |

## What a run does

1. It stops unless the tape types its story and the README example equals `motd.py`.
2. It stops unless the worktree is clean and `HEAD` is an ancestor of `origin/main`.
3. It builds the `adapterPython` package of the recorded commit.
4. It starts a container from the Arch Linux image, with the host name `demo` and no network.
5. It mounts the closure of `adapterPython` read-only, and copies the adapter and the manifest to `/demo`.
6. It runs the tape in VHS. ffmpeg reduces the GIF to 8 frames each second.
7. It removes the container.
8. It runs the gates. Then it replaces the GIF.

The session is the account `root` of the container, which is the unprivileged account of the operator on the host.
`python` in the session is `adapterPython`, so the recording runs the library of the recorded commit.

## Limits of the recording

- The image has no `/etc/motd`, so the first plan lists one addition.
- `converge` prints nothing when it succeeds. The second plan and `cat /etc/motd` show its effect.
- The tape uses font size 18. The adapter and the manifest then stay on one screen.

## Gates

The first, hidden line of the tape enters the container under `script`.
The transcript is a file on the host. The session writes one status line for each command.
A gate that fails publishes nothing.

- **Sources.** The hidden entry line comes first. Each visible typed line is a command of the story in `record.py`. The README example equals `motd.py`.
- **Statuses.** Each command ended with status 0.
- **Story.** The transcript holds each command with its expected output. The first plan lists `+ /etc/motd` only, the second no change.
- **Identifiers.** The transcript, without terminal controls, holds none of the patterns below.
- **Budget.** The GIF is 1200x600, at most 20 seconds and at most 1 MB.

The identifier gate searches for these patterns, with the account and the hostname of the maintainer:

- `-dirty`
- `/home/<account>` and `C:\Users\<account>`
- `<account>@` and `@<hostname>`
- An email address other than `git@<host>`

It has no exception list.
