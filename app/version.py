"""The release this tree was last tagged as, reported in the OpenAPI `info`.

Releases are tagged `vYYYY.M.D` with a `.N` suffix for a same-day rebuild
(the release records under `ops/environments/*/releases/`). Set this to the
tag being cut, without the `v`, in the release commit.

`pyproject.toml`'s `version` is deliberately NOT the release number. It is
copied into `uv.lock`, and `scripts/build_dependency_images.sh` derives the
API dependency image tag from a hash of `uv.lock`: bumping it on every
release would invalidate the pinned base image and stop the build pipeline
until a new base image is built and re-pinned (it did, on v2026.9.12). It
changes only when the dependencies do.
"""

RELEASE_VERSION = "2026.12.15.1"
