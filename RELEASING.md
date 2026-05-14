# Releasing

The project follows semantic versioning. Tags drive releases.

## Cut a release

1. Make sure `main` is green.
2. Decide the version, e.g. `v0.2.0`.
3. Tag the commit:

   ```bash
   git tag -s v0.2.0 -m "v0.2.0"
   git push origin v0.2.0
   ```

4. CI runs `release.yml` and publishes:
   - `ai-architect-mcp` to PyPI (trusted publishing, no API token needed).
   - `ghcr.io/sepanniemi/ai-architect-mcp:<tag>` and `:latest` to GHCR.

## Pre-releases

Use a tag like `v0.2.0rc1`. Trusted publishing flag treats these as
pre-releases on PyPI.

## Hotfix branches

Maintain a hotfix branch off the relevant tag. Tag from there.
