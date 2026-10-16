#!/usr/bin/env -S uv run --script
"""Ensure that a compatible Javy executable is installed.

Downloads pre-compiled Javy release binaries from Bytecode Alliance
for macOS and Linux (ARM and x86_64) if not already present.
"""

from __future__ import annotations

import argparse
import gzip
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_VERSION = "9.1.0"
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BIN_DIR = REPO_ROOT / "bin"


class JavyError(Exception):
    """Exception raised for errors during Javy resolution or installation."""


def get_platform_info() -> tuple[str, str]:
    """Return (os_name, arch) formatted for Javy release assets."""
    sys_name = platform.system().lower()
    machine = platform.machine().lower()

    if sys_name == "darwin":
        os_name = "macos"
    elif sys_name == "linux":
        os_name = "linux"
    elif sys_name == "windows":
        os_name = "windows"
    else:
        raise JavyError(f"Unsupported operating system: {platform.system()}")

    if machine in ("arm64", "aarch64"):
        arch = "arm"
    elif machine in ("x86_64", "amd64"):
        arch = "x86_64"
    else:
        raise JavyError(f"Unsupported CPU architecture: {platform.machine()}")

    return os_name, arch


def check_version(executable: Path | str, expected_version: str) -> bool:
    """Check if an executable runs and matches the expected Javy version."""
    try:
        res = subprocess.run(
            [str(executable), "--version"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        if res.returncode == 0:
            version_str = res.stdout.strip()
            # e.g., "javy 9.1.0"
            return expected_version in version_str
    except (OSError, subprocess.SubprocessError):
        return False
    return False


def download_javy(target_path: Path, version: str) -> None:
    """Download and install the Javy binary for the current host system."""
    os_name, arch = get_platform_info()
    asset_name = f"javy-{arch}-{os_name}-v{version}.gz"
    download_url = f"https://github.com/bytecodealliance/javy/releases/download/v{version}/{asset_name}"

    sys.stderr.write(
        f"==> Downloading Javy v{version} for {os_name}/{arch} from:\n    {download_url}\n"
    )

    target_path.parent.mkdir(parents=True, exist_ok=True)

    req = urllib.request.Request(
        download_url,
        headers={"User-Agent": "atjson-py-ensure-javy"},
    )

    with tempfile.NamedTemporaryFile(
        dir=target_path.parent, delete=False, suffix=".tmp"
    ) as tmp_file:
        tmp_path = Path(tmp_file.name)
        try:
            with urllib.request.urlopen(req) as resp:
                decompressed_content = gzip.decompress(resp.read())
                tmp_file.write(decompressed_content)

            tmp_file.flush()
            # Make executable
            os.chmod(tmp_path, 0o755)

            # Atomically replace target
            tmp_path.replace(target_path)

            # Also cache in user cache dir for fast reuse across builds
            try:
                cache_dir = (
                    Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
                    / "javy"
                    / f"v{version}"
                )
                cache_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target_path, cache_dir / target_path.name)
            except OSError:
                pass
        except (urllib.error.URLError, gzip.BadGzipFile, OSError) as err:
            if tmp_path.exists():
                tmp_path.unlink()
            raise JavyError(
                f"Failed to download or install Javy from {download_url}: {err}"
            ) from err

    sys.stderr.write(f"==> Successfully installed Javy at {target_path}\n")


def ensure_javy(
    version: str = DEFAULT_VERSION,
    target_dir: Path = DEFAULT_BIN_DIR,
    force: bool = False,
    allow_system_path: bool = True,
) -> Path:
    """Ensure Javy is available and return the Path to the binary."""
    binary_name = "javy.exe" if platform.system().lower() == "windows" else "javy"
    local_target = target_dir / binary_name

    if not force:
        # 1. Check local repo bin directory first
        if local_target.is_file() and check_version(local_target, version):
            return local_target

        # 2. Check system PATH if allowed
        if allow_system_path:
            system_javy = shutil.which("javy")
            if system_javy and check_version(system_javy, version):
                return Path(system_javy)

        # 3. Check user cache (~/.cache/javy/v{version}/javy)
        cache_dir = (
            Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
            / "javy"
            / f"v{version}"
        )
        cached_binary = cache_dir / binary_name
        if cached_binary.is_file() and check_version(cached_binary, version):
            target_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cached_binary, local_target)
            return local_target

    # 4. Download into local bin directory
    download_javy(local_target, version)

    if not check_version(local_target, version):
        raise JavyError(f"Installed Javy binary at {local_target} failed validation.")

    return local_target



def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        default=os.environ.get("JAVY_VERSION", DEFAULT_VERSION),
        help=f"Javy version to ensure (default: {DEFAULT_VERSION})",
    )
    parser.add_argument(
        "--bin-dir",
        type=Path,
        default=DEFAULT_BIN_DIR,
        help=f"Directory to install javy into (default: {DEFAULT_BIN_DIR})",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force download even if already present",
    )
    parser.add_argument(
        "--no-system",
        action="store_true",
        help="Do not check system PATH for an existing binary",
    )
    parser.add_argument(
        "--print-path",
        action="store_true",
        help="Print the absolute path to the javy binary to stdout",
    )

    args = parser.parse_args()

    try:
        javy_path = ensure_javy(
            version=args.version,
            target_dir=args.bin_dir,
            force=args.force,
            allow_system_path=not args.no_system,
        )
        if args.print_path:
            print(javy_path)
        else:
            sys.stderr.write(f"Javy executable ready: {javy_path}\n")
        return 0
    except (JavyError, OSError) as e:
        sys.stderr.write(f"Error: {e}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
