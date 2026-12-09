import subprocess
import sys
import time
from pathlib import Path

import pytest
from testcontainers.core.docker_client import DockerClient
from testcontainers.core.labels import LABEL_SESSION_ID, SESSION_ID

from pytest_testcontainers_compose.utils import DockerComposeBuilder
from pytest_testcontainers_compose.utils.pytest_testcontainers_compose import (
    add_reaper_labels,
)

RESOURCES = Path(__file__).parent / "resources"


def test_add_reaper_labels() -> None:
    builder = DockerComposeBuilder().from_base(RESOURCES / "docker-compose.labels.yaml")
    add_reaper_labels(builder.spec)
    labels = {LABEL_SESSION_ID: SESSION_ID}
    assert builder.spec.model_dump(exclude_none=True) == {
        "services": {
            "app": {
                "image": "alpine:3.20",
                "command": "sleep infinity",
                "labels": labels,
                "volumes": ["data:/data"],
            },
            "worker": {
                "image": "alpine:3.20",
                "labels": [
                    "existing=label",
                    "${LABEL_PREFIX}.owner=team",
                    f"{LABEL_SESSION_ID}={SESSION_ID}",
                ],
                "networks": ["backend"],
            },
        },
        "networks": {
            "backend": {"labels": {"existing": "label", **labels}},
            "shared": {"external": {"name": "shared"}},
            "default": {"labels": labels},
        },
        "volumes": {"data": {"labels": labels}},
    }


# Ryuk sometimes misses the session filter: https://github.com/testcontainers/testcontainers-python/issues/1114
@pytest.mark.flaky(reruns=2, only_rerun=["AssertionError"])
def test_ryuk_removes_project_of_killed_session(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            RESOURCES / "killed_session.py",
            RESOURCES / "docker-compose.ryuk.yaml",
            tmp_path,
        ],
        capture_output=True,
        check=False,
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
