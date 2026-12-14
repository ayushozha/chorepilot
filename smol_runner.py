"""One local Linux microVM per experiment. Fork the warm guest for concurrent trials."""
import json
import os
import platform
import subprocess
import tarfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / "private"
SOURCES = ("worker.py", "policy.py", "notte_runner.py", "tracing.py")
CREDENTIALS = {"NOTTE_API_KEY": "api.notte.cc", "TRACEROOT_API_KEY": "app.traceroot.ai"}
TRACE_SDK = "traceroot==0.5.2"
PYTHON = "3.12"


def _runtime():
    """Cross-install on the host so the guest never needs access to package registries."""
    arch = {"arm64": "aarch64", "aarch64": "aarch64", "x86_64": "x86_64"}[platform.machine()]
    bundle = PRIVATE / f"musl-guest-{arch}-{PYTHON}-{TRACE_SDK}.tar"
    if bundle.exists():
        return bundle
    packages = PRIVATE / f"deps-musl-{arch}-{TRACE_SDK}"
    runtimes = PRIVATE / "runtime"
    subprocess.run(["uv", "python", "install", "--no-bin", "--install-dir", runtimes,
                    f"cpython-{PYTHON}-linux-{arch}-musl"], check=True)
    python = next(runtimes.glob(f"cpython-{PYTHON}.*-linux-{arch}-musl"))
    subprocess.run(["uv", "pip", "install", "--python-version", PYTHON, "--python-platform",
                    f"{arch}-unknown-linux-musl", "--only-binary", ":all:", "--target", packages,
                    TRACE_SDK], check=True)
    temp = bundle.with_suffix(".tmp")
    with tarfile.open(temp, "w", format=tarfile.GNU_FORMAT) as tar:
        tar.add(python, "python")
        tar.add(packages, "packages")
    temp.replace(bundle)
    return bundle


class Smol:
    def __init__(self):
        self.name = f"chore-{uuid.uuid4().hex[:10]}"
        isolated_cli = PRIVATE / ".local/bin/smolvm"
        self.cli = str(isolated_cli) if isolated_cli.exists() else "smolvm"
        self.env = os.environ.copy()
        if isolated_cli.exists():
            self.env["HOME"] = str(PRIVATE)
        for line in (ROOT / ".env").read_text().splitlines():
            key, _, value = line.partition("=")
            if key in CREDENTIALS or key in ("TRACEROOT_PROJECT_ID", "NOTTE_VAULT_ID"):
                self.env.setdefault(key, value.strip().strip("'\""))

    def _machine(self, *args, timeout=120):
        result = subprocess.run([self.cli, "machine", *args], env=self.env, text=True,
                                capture_output=True, timeout=timeout)
        if result.returncode:
            error = result.stderr or result.stdout
            for key in (*CREDENTIALS, "NOTTE_VAULT_ID"):
                if self.env.get(key):
                    error = error.replace(self.env[key], "[redacted]")
            raise RuntimeError(f"smolvm {args[0]} failed: {error[-800:]}")
        return result.stdout

    def __enter__(self):
        PRIVATE.mkdir(exist_ok=True)
        bundle = _runtime()
        flags = []
        for key, host in CREDENTIALS.items():
            if not self.env.get(key):
                raise ValueError(f"Missing {key}")
            flags += ["--allow-host", host, "--credential", f"{key.removesuffix('_API_KEY')}={key}@{host}"]
        self._machine("create", "--name", self.name, "--cpus", "2", "--mem", "768",
                      "--storage", "1", "--overlay", "1", *flags)
        try:
            self._machine("start", "--name", self.name, "--branchable")
            self._machine("cp", bundle, f"{self.name}:/workspace/guest.tar")
            self._machine("exec", "--name", self.name, "--", "tar", "-C", "/workspace",
                          "-xf", "/workspace/guest.tar")
            for file in SOURCES:
                self._machine("cp", ROOT / file, f"{self.name}:/workspace/{file}")
            return self
        except BaseException:
            self._delete(self.name)
            raise

    def _delete(self, name):
        self._machine("delete", "--name", name, "--force")

    def __exit__(self, *exc):
        self._delete(self.name)

    def _run(self, name, payload):
        secret = ["--secret-env", "NOTTE_VAULT_ID=NOTTE_VAULT_ID"] if self.env.get("NOTTE_VAULT_ID") else []
        # A checkpoint can duplicate guest RNG state. Give OpenTelemetry a fresh host seed per run.
        output = self._machine(
            "exec", "--name", name, "--workdir", "/workspace", "--timeout", "100s",
            "-e", "PYTHONPATH=/workspace/packages",
            "-e", "TRACEROOT_PROJECT_ID=" + self.env["TRACEROOT_PROJECT_ID"],
            *secret, "--", "/workspace/python/bin/python3", "-c",
            "import json,sys,random; random.seed(sys.argv[1]); import worker; "
            "print(json.dumps(worker.run(json.loads(sys.argv[2]))))",
            uuid.uuid4().hex, json.dumps(payload),
        )
        result = json.loads(output.strip().splitlines()[-1])
        result.update(machine=name, parent_machine=self.name if name != self.name else None)
        return result

    def run(self, payload):
        return self._run(self.name, payload)

    def fork(self, payloads):
        if not 1 <= len(payloads) <= 4:
            raise ValueError("Expected one to four trials")
        prefix = self.name + "-trial"
        names = [f"{prefix}-{i}" for i in range(len(payloads))]
        self._machine("branch", "--from", self.name, "--count", str(len(names)),
                      "--name-prefix", prefix, "--no-wait-ready")
        try:
            with ThreadPoolExecutor(max_workers=len(names)) as pool:
                return list(pool.map(self._run, names, payloads))
        finally:
            for name in names:
                self._delete(name)
