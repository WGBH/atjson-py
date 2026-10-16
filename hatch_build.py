import os
import subprocess
from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class WASMBuildHook(BuildHookInterface):
    """Hatch build hook to compile the atjson WebAssembly binary."""

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        root = Path(self.root)
        wasm_file = root / "src" / "atjson_py" / "atjson.wasm"

        # If atjson.wasm already exists (e.g. built during sdist step, or bundled in sdist),
        # skip rebuilding unless FORCE_BUILD_WASM is set.
        if (
            wasm_file.exists()
            and os.environ.get("FORCE_BUILD_WASM") != "1"
            and (self.target_name == "wheel" or not (root / "wasm_builder").is_dir())
        ):
            return


        build_script = root / "scripts" / "build_wasm.sh"
        if not build_script.exists():
            raise FileNotFoundError(f"Build script not found: {build_script}")

        subprocess.run(["bash", str(build_script)], cwd=str(root), check=True)

