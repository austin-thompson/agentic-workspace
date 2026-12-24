"""Compare subprocess outcomes without requiring installed project tools."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from native import CHECKS, native


def contract():
    with TemporaryDirectory() as tmp:
        # Match the CLI root even when Windows TEMP uses a short path alias.
        root = Path(tmp).resolve()
        (root / ".git").mkdir()
        caller = dict(kind="workspace", projects=["repo/unknown"])
        assert native(root, caller, "test", "unknown")["status"] == "unsupported"
        for cmd, status, code in [
            ([sys.executable, "-c", "pass"], "passed", 0),
            ([sys.executable, "-c", "raise SystemExit(9)"], "failed", 9),
            ([str(root / "absent")], "unavailable", 127),
        ]:
            CHECKS["."]["test"] = [cmd]
            result = native(root, caller, "test")
            assert (result["status"], result["code"]) == (status, code), result


if __name__ == "__main__":
    contract()
