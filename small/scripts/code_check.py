"""Run the short Python examples in syntax explanations and check they print what the text claims.

Used twice: to keep only correct teacher examples when building the dataset, and to measure how often
the trained model's own examples actually work.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

# Examples must be small, self-contained demonstrations; anything touching the system is rejected unrun.
BANNED = re.compile(r"\b(input|eval|exec|compile|__import__|breakpoint|globals|getattr|setattr)\s*\(|"
                    r"\bimport\s+(os|sys|subprocess|socket|shutil|requests|urllib|http|ctypes|signal|threading|"
                    r"multiprocessing|asyncio|pickle|importlib|builtins)\b|"
                    r"\bfrom\s+(os|sys|subprocess|socket|shutil|requests|urllib|http|ctypes|importlib|builtins)\b")
MAX_LINES = 14


def split_example(reply: str):
    """Return (code, expected_output or None) from a reply with ```python code``` and an optional Output block."""
    code = re.search(r"```(?:python|py)\s*\n(.*?)```", reply, flags=re.S)
    if not code:
        return None, None
    after = reply[code.end():]
    out = re.search(r"Output:?\s*\n?```[a-z]*\s*\n(.*?)```", after, flags=re.S | re.I)
    return code.group(1).strip("\n"), (out.group(1).strip("\n") if out else None)


def run_snippet(code: str, timeout: float = 3.0):
    """Run code in an empty temp folder with an isolated interpreter. Returns (ok, stdout)."""
    if BANNED.search(code) or len(code.splitlines()) > MAX_LINES:
        return False, ""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "example.py"
        path.write_text(code, encoding="utf-8")
        try:
            res = subprocess.run([sys.executable, "-I", "-S", str(path)], cwd=tmp, capture_output=True,
                                 text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return False, ""
    return res.returncode == 0, res.stdout


def normalize_output(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def verify_reply(reply: str):
    """(has_code, runs, output_matches). output_matches is None when the reply states no output."""
    code, expected = split_example(reply)
    if code is None:
        return False, False, None
    ok, out = run_snippet(code)
    if not ok:
        return True, False, False if expected is not None else None
    return True, True, (normalize_output(out) == normalize_output(expected)) if expected is not None else None


if __name__ == "__main__":
    demo = ("A for loop repeats code for each item.\n\n```python\nfor n in range(3):\n    print(n)\n```\n"
            "Output:\n```\n0\n1\n2\n```")
    print(verify_reply(demo))
