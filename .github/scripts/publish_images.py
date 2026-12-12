"""Publish the exact multi-architecture indexes built for a stable release."""

import argparse
import hashlib
import json
import os
import re
import subprocess

IMAGES = ("oryh-api", "oryh-console", "oryh-flow-runner")
GHCR = "ghcr.io/aie-enginehub"


def inspect(ref: str) -> str:
    raw = subprocess.check_output(
        ["skopeo", "inspect", "--retry-times", "3", "--raw", f"docker://{ref}"]
    )
    platforms = [item.get("platform", {}) for item in json.loads(raw).get("manifests", [])]
    for arch in ("amd64", "arm64"):
        if not any(p.get("os") == "linux" and p.get("architecture") == arch for p in platforms):
            raise ValueError(f"{ref} has no linux/{arch} image")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def copy_verified(source: str, digest: str, target: str) -> None:
    subprocess.run(
        ["skopeo", "copy", "--all", "--preserve-digests", "--retry-times", "3",
         f"docker://{source}@{digest}", f"docker://{target}"],
        check=True,
    )
    if inspect(target) != digest:
        raise ValueError(f"Index digest mismatch for {target}")
    print(f"Verified {target} at {digest}", flush=True)


def publish(registry: str, tag: str) -> None:
    if not re.fullmatch(r"v\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d+)?", tag):
        raise ValueError("Expected a calendar release tag")
    target = GHCR
    if registry == "dockerhub":
        namespace = os.environ.get("DOCKERHUB_NAMESPACE", "oryh")
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", namespace):
            raise ValueError("Invalid Docker Hub namespace")
        target = f"docker.io/{namespace}"

    # Pin every source before writing any destination. A failed or partial
    # release must not promote just the images that happened to build.
    indexes = {image: inspect(f"{GHCR}/{image}:{tag}") for image in IMAGES}
    if registry == "dockerhub":
        for image, digest in indexes.items():
            copy_verified(f"{GHCR}/{image}", digest, f"{target}/{image}:{tag}")

    # A retry can be for an older stable version, including after a newer
    # release was published while these images were being built.
    latest = subprocess.check_output(
        ["gh", "api", "repos/AIE-enginehub/Oryh/releases/latest", "--jq", ".tag_name"],
        text=True,
    ).strip()
    if latest != tag:
        print(f"Kept latest unchanged: GitHub's latest release is {latest}, not {tag}")
        return

    for image, digest in indexes.items():
        copy_verified(f"{target}/{image}", digest, f"{target}/{image}:latest")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", choices=("ghcr", "dockerhub"))
    parser.add_argument("tag")
    args = parser.parse_args()
    publish(args.registry, args.tag)
