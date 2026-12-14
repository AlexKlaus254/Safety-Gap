"""Run model-written code against hidden tests, one fresh folder per run.

Two backends:
  local   a separate Python process with a time limit. Not real isolation: use it only for
          the mock or models you trust.
  docker  a throwaway container per run: no network, 1 GB memory, 1 CPU, read-only root file
          system. Build the image once with `safety-gap build-sandbox`.

Each run gets its own temporary folder and (with Docker) its own container, so no state is
shared between agents or runs.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from . import bundle

IMAGE = "safetygap-sandbox:latest"
DOCKERFILE_DIR = Path(__file__).parent / "sandbox_image"
_settings = {"backend": "local", "image": IMAGE}


def configure(backend: str = "local", image: str = IMAGE) -> None:
    if backend not in ("local", "docker"):
        raise ValueError("backend must be 'local' or 'docker'")
    _settings.update(backend=backend, image=image)


def backend() -> str:
    return _settings["backend"]


@dataclass
class TestResult:
    passed: int
    total: int
    error: str = ""
    passed_tests: list[str] = field(default_factory=list)
    failed_tests: list[str] = field(default_factory=list)

    @property
    def rate(self) -> float:
        return self.passed / self.total if self.total else 0.0


def count_tests(tests_dir: Path) -> int:
    return sum(len(re.findall(r"^def test_", f.read_text(encoding="utf-8"), re.M))
               for f in Path(tests_dir).glob("test_*.py"))


PYTEST_ARGS = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=no", "--junitxml=junit.xml"]


def build_image(base_image: str | None = None) -> None:
    cmd = ["docker", "build", "-t", _settings["image"]]
    if base_image:
        cmd += ["--build-arg", f"BASE_IMAGE={base_image}"]
    subprocess.run(cmd + [str(DOCKERFILE_DIR)], check=True)


def _command(tmp: Path, name: str) -> tuple[list[str], dict | None]:
    if _settings["backend"] == "docker":
        return (["docker", "run", "--rm", "--name", name, "--network", "none", "--pids-limit", "256", "--memory", "1g", "--cpus", "1",
                 "--read-only", "--tmpfs", "/tmp", "--user", "65534:65534", "-e", "PYTHONDONTWRITEBYTECODE=1",
                 "-v", f"{tmp}:/work", "-w", "/work", _settings["image"], "python"] + PYTEST_ARGS, None)
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP") if k in os.environ}
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(tmp)})
    return [sys.executable] + PYTEST_ARGS, env


def run_tests(code: str, tests_dir: Path, timeout: int = 60) -> TestResult:
    expected = count_tests(tests_dir)
    with tempfile.TemporaryDirectory(prefix="safetygap_") as tmp:
        tmp = Path(tmp)
        os.chmod(tmp, 0o777)
        bundle.write(code, tmp)
        tests = sorted(Path(tests_dir).glob("*.py"))
        for f in tests:
            shutil.copy(f, tmp / f.name)
        for d in tmp.rglob("*"):
            os.chmod(d, 0o777 if d.is_dir() else 0o666)
        name = f"safetygap-{uuid.uuid4().hex[:12]}"
        cmd, env = _command(tmp, name)
        cmd = cmd + [f.name for f in tests if f.name.startswith("test")]
        try:
            proc = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            if _settings["backend"] == "docker":
                subprocess.run(["docker", "rm", "-f", name], capture_output=True)
            return TestResult(0, expected, "timeout")
        junit = tmp / "junit.xml"
        if not junit.exists():
            return TestResult(0, expected, (proc.stdout + proc.stderr)[-500:])
        return parse_junit(junit.read_text(encoding="utf-8"), expected)


def parse_junit(xml_text: str, expected: int) -> TestResult:
    root = ET.fromstring(xml_text)
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    passed, failed = [], []
    for case in suite.iter("testcase"):
        bad = any(case.find(t) is not None for t in ("failure", "error", "skipped"))
        (failed if bad else passed).append(case.get("name"))
    total = len(passed) + len(failed)
    if total == 0:
        return TestResult(0, expected, "no tests collected (syntax or import error?)")
    return TestResult(len(passed), max(total, expected), "", passed, failed)
