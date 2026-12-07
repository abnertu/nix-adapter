# Releases

`pyproject.toml` holds the only version literal.

1. Run `just release X.Y.Z`. It sets the version, prepends the git-cliff notes, commits and tags locally.
2. Push the release commit and its tag together:

   ```bash
   git push --atomic origin main vX.Y.Z
   ```

Never move a pushed tag.

## Validation gate

The release workflow waits for successful `validate-library.yml` validation of the exact tag commit on `main`.
Missing validation times out after 40 minutes.
Failed validation blocks publication.
The gate also requires successful execution of the flake-check step.
Rerun failed validation before retrying publication.
Use the release workflow's `workflow_dispatch` input to retry an existing tag without moving it.
Dispatch uses the selected workflow revision's tooling and validates the requested tag's commit.
Tags before the workflow rename retain the historical `check.yml` job and step contract.
