import subprocess
import sys
import time
from pathlib import Path

import pytest
from pytest_testcontainers_compose.utils import DockerComposeBuilder
from testcontainers.core.docker_client import DockerClient

RESOURCES = Path(__file__).parent / "resources"


def test_add_labels():
    builder = DockerComposeBuilder().from_base(RESOURCES / "docker-compose.labels.yaml")
    builder.add_labels({"session": "1"})
    assert builder.spec.model_dump(exclude_none=True) == {
        "services": {
            "app": {
                "image": "alpine:3.20",
                "command": "sleep infinity",
                "labels": {"session": "1"},
                "volumes": ["data:/data"],
            },
            "worker": {
                "image": "alpine:3.20",
                "labels": {"existing": "label", "session": "1"},
                "networks": ["backend"],
            },
        },
        "networks": {
            "backend": {"labels": {"session": "1"}},
            "shared": {"external": {"name": "shared"}},
            "default": {"labels": {"session": "1"}},
        },
        "volumes": {"data": {"labels": {"session": "1"}}},
    }


# Ryuk sometimes misses the session filter: https://github.com/testcontainers/testcontainers-python/issues/1114
@pytest.mark.flaky(reruns=2, only_rerun=["AssertionError"])
def test_ryuk_removes_project_of_killed_session(tmp_path: Path):
    result = subprocess.run(
        [
            sys.executable,
            RESOURCES / "killed_session.py",
            RESOURCES / "docker-compose.ryuk.yaml",
            tmp_path,
        ],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == -9, result.stderr
    project = result.stdout.strip()
    label = f"com.docker.compose.project={project}"

    client = DockerClient().client

    def remaining() -> list[str | None]:
        filters = {"label": label}
        return [
            *(
                c.name
                for c in client.containers.list(
                    all=True, filters=filters, ignore_removed=True
                )
            ),
            *(n.name for n in client.networks.list(filters=filters)),
            *(v.name for v in client.volumes.list(filters=filters)),
        ]

    deadline = time.monotonic() + 10
    while (resources := remaining()) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert not resources
