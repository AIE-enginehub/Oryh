"""Offline registry tests: never log in, push an image or contact GitHub."""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public" if (ROOT / "public/.github").is_dir() else ROOT
SPEC = importlib.util.spec_from_file_location("publish_images", PUBLIC / ".github/scripts/publish_images.py")
images = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(images)
TAG = "v2026.12.12"


def index(*arches):
    return json.dumps({"manifests": [
        {"platform": {"os": "linux", "architecture": arch}} for arch in arches
    ]}).encode()


@pytest.fixture
def registry(monkeypatch):
    manifests = {}
    for i, image in enumerate(images.IMAGES):
        raw = index("amd64", "arm64", "unknown") + b" " * i
        name = f"docker://{images.GHCR}/{image}"
        manifests[f"{name}:{TAG}"] = raw
        manifests[f"{name}@sha256:{hashlib.sha256(raw).hexdigest()}"] = raw
    copies = []

    def output(cmd, **kwargs):
        if cmd[0] == "gh":
            assert cmd[2].endswith("/releases/latest")
            return TAG
        assert cmd[:2] == ["skopeo", "inspect"] and "--raw" in cmd
        return manifests[cmd[-1]]

    def run(cmd, *, check):
        assert check and cmd[:2] == ["skopeo", "copy"]
        assert "--all" in cmd and "--preserve-digests" in cmd
        src, dest = cmd[-2:]
        assert "@sha256:" in src
        copies.append(dest)
        raw = manifests[src]
        manifests[dest] = raw
        manifests[dest.rsplit(":", 1)[0] + "@sha256:" + hashlib.sha256(raw).hexdigest()] = raw

    monkeypatch.delenv("DOCKERHUB_NAMESPACE", raising=False)
    monkeypatch.setattr(subprocess, "check_output", output)
    monkeypatch.setattr(subprocess, "run", run)
    return manifests, copies


@pytest.mark.parametrize("registry_name", ["ghcr", "dockerhub"])
def test_multiarch_tags_match_ghcr(registry, registry_name):
    manifests, copies = registry
    images.publish(registry_name, TAG)
    target = images.GHCR if registry_name == "ghcr" else "docker.io/oryh"
    assert len(copies) == (3 if registry_name == "ghcr" else 6)
    for name in images.IMAGES:
        source = manifests[f"docker://{images.GHCR}/{name}:{TAG}"]
        for tag in (TAG, "latest"):
            assert manifests[f"docker://{target}/{name}:{tag}"] == source


def test_incomplete_release_does_not_promote(registry):
    manifests, copies = registry
    manifests[f"docker://{images.GHCR}/oryh-flow-runner:{TAG}"] = index("amd64")
    with pytest.raises(ValueError, match="linux/arm64"):
        images.publish("dockerhub", TAG)
    assert not copies


def test_mirror_corruption_stops_before_latest(registry, monkeypatch):
    _, copies = registry
    inspect = images.inspect
    monkeypatch.setattr(images, "inspect", lambda ref: "wrong" if ref.startswith("docker.io/") else inspect(ref))
    with pytest.raises(ValueError, match="digest mismatch"):
        images.publish("dockerhub", TAG)
    assert copies == [f"docker://docker.io/oryh/oryh-api:{TAG}"]


def test_backfill_does_not_move_latest(registry, monkeypatch):
    _, copies = registry
    monkeypatch.setenv("DOCKERHUB_NAMESPACE", "another-org")
    output = subprocess.check_output
    monkeypatch.setattr(subprocess, "check_output", lambda cmd, **kw:
                        "v2026.12.13" if cmd[0] == "gh" else output(cmd, **kw))
    images.publish("dockerhub", TAG)
    assert copies == [f"docker://docker.io/another-org/{name}:{TAG}" for name in images.IMAGES]


def test_only_release_tags_and_plain_namespaces(registry, monkeypatch):
    with pytest.raises(ValueError, match="tag"):
        images.publish("dockerhub", "main")
    monkeypatch.setenv("DOCKERHUB_NAMESPACE", "example.com/elsewhere")
    with pytest.raises(ValueError, match="namespace"):
        images.publish("dockerhub", TAG)


def test_release_matrix_matches_compose_services():
    workflow = (PUBLIC / ".github/workflows/ghcr.yml").read_text()
    compose = (ROOT / ("docker-compose.standalone.yml" if PUBLIC != ROOT else "docker-compose.yml")).read_text()
    assert "platforms: linux/amd64,linux/arm64" in workflow
    assert "types: [published]" in workflow
    for image in images.IMAGES:
        assert f"- image: {image}\n" in workflow
        assert f":-{image}}}" in compose
