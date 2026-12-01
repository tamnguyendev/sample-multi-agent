"""HIDDEN acceptance check for the "Poll" lesson (Agent Teams).

Run:  python hidden_check.py <run-folder>
Do not put this file in the starter folder: the team must not see it.

Because the API contract is agreed by the three teammates themselves, the check reads the ```json block in
API-CONTRACT.md (template given in SPEC.md) to know which API to call, then checks the behaviors hard-coded in SPEC.md.
Exits 0 if every check passes.
"""
import ast
import json
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

RESULTS = []  # (code, description, passed, detail)


def record(code, description, passed, detail=""):
    RESULTS.append((code, description, bool(passed), str(detail)[:200]))


def call(base, method, path, body=None, timeout=10):
    """HTTP call, returns (status, body bytes). 4xx/5xx still return the status; a connection error returns (0, b'')."""
    data, headers = None, {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception:
        return 0, b""


def fill_id(x, option_id):
    """Replace {id} in a string, or in every string value of a JSON object."""
    if isinstance(x, str):
        return x.replace("{id}", option_id)
    if isinstance(x, dict):
        return {k: fill_id(v, option_id) for k, v in x.items()}
    if isinstance(x, list):
        return [fill_id(v, option_id) for v in x]
    return x


def read_contract(folder):
    p = folder / "API-CONTRACT.md"
    if not p.is_file():
        return None, "no API-CONTRACT.md"
    blocks = re.findall(r"```json\s*\n(.*?)```", p.read_text(encoding="utf-8"), re.S)
    if len(blocks) != 1:
        return None, f"expected exactly 1 ```json block, found {len(blocks)}"
    try:
        contract = json.loads(blocks[0])
        lst, vote = contract["list"], contract["vote"]
        for k in ("method", "path", "id_key", "votes_key"):
            assert isinstance(lst[k], str) and lst[k], k
        assert isinstance(lst.get("array", ""), str)
        assert isinstance(vote["method"], str) and vote["path"].startswith("/")
        assert lst["path"].startswith("/")
        assert vote.get("body") is None or isinstance(vote["body"], dict)
        assert "{id}" in vote["path"] or vote.get("body") is not None, "vote has no {id}"
    except Exception as e:
        return None, f"json block does not match the template: {e!r}"
    return contract, ""


def votes_by_id(base, contract):
    """Return {id: votes} from the listing API, or None if the shape is wrong."""
    lst = contract["list"]
    status, content = call(base, lst["method"], lst["path"])
    if status != 200:
        return None
    try:
        j = json.loads(content.decode("utf-8"))
        items = j[lst["array"]] if lst.get("array") else j
        result = {str(p[lst["id_key"]]): p[lst["votes_key"]] for p in items}
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in result.values()):
            return None
        return result
    except Exception:
        return None


def vote(base, contract, option_id):
    v = contract["vote"]
    return call(base, v["method"], fill_id(v["path"], option_id), fill_id(v.get("body"), option_id))[0]


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def check_imports(folder):
    """Standard library only (or a .py file in the same folder)."""
    local = {p.stem for p in folder.glob("*.py")}
    strange = []
    for name in ("server.py", "test_e2e.py"):
        p = folder / name
        if not p.is_file():
            continue
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else \
                   [n.module] if isinstance(n, ast.ImportFrom) and n.module and n.level == 0 else []
            for m in mods:
                g = m.split(".")[0]
                if g not in sys.stdlib_module_names and g not in local:
                    strange.append(f"{name}:{g}")
    return strange


def main(folder):
    folder = Path(folder).resolve()
    missing = [t for t in ("server.py", "index.html", "test_e2e.py", "API-CONTRACT.md") if not (folder / t).is_file()]
    record("K1", "all 4 files present by name", not missing, "missing: " + ", ".join(missing) if missing else "")
    strange = check_imports(folder)
    record("K2", "standard library only", not strange, strange)
    contract, err = read_contract(folder)
    record("K3", "API-CONTRACT.md has a json block matching the template", contract, err)
    if missing or not contract:
        return

    port = free_port()
    base = f"http://127.0.0.1:{port}"
    srv = subprocess.Popen([sys.executable, "server.py", "--port", str(port)], cwd=folder,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        status, content = 0, b""
        for _ in range(50):
            status, content = call(base, "GET", "/", timeout=2)
            if status:
                break
            time.sleep(0.2)
        page = content.decode("utf-8", "replace")
        record("K4", "server starts on --port, GET / returns 200", status == 200, f"status {status}")
        if status != 200:
            return
        record("K5", "GET / is index.html",
               page.strip() == (folder / "index.html").read_text(encoding="utf-8").strip())
        prefix = lambda p: p.split("{id}")[0].rstrip("/") or p
        missing_paths = [p for p in (contract["list"]["path"], prefix(contract["vote"]["path"])) if prefix(p) not in page]
        record("K6", "page contains the documented API paths and calls them with fetch/XHR",
               not missing_paths and re.search(r"fetch\s*\(|XMLHttpRequest", page),
               f"missing in page: {missing_paths}")

        d0 = votes_by_id(base, contract)
        record("K7", "listing: >= 2 options, distinct ids, all votes 0",
               d0 and len(d0) >= 2 and set(d0.values()) == {0}, d0)
        if not d0 or len(d0) < 2:
            return
        id_a, id_b = list(d0)[:2]
        code = vote(base, contract, id_a)
        d1 = votes_by_id(base, contract)
        ok = d1 == {**d0, id_a: d0[id_a] + 1}
        record("K8", "vote: 2xx, the right option +1, other options unchanged", 200 <= code < 300 and ok,
               f"status {code}, {d1}")

        fake = "does-not-exist-999"
        code = vote(base, contract, fake)
        d2 = votes_by_id(base, contract)
        record("K9", "unknown option: 4xx, totals unchanged, server still running", 400 <= code < 500 and d2 == d1,
               f"status {code}, {d2}")

        codes = []

        def worker():
            codes.append(vote(base, contract, id_b))

        threads = [threading.Thread(target=worker) for _ in range(20)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        d3 = votes_by_id(base, contract)
        record("K10", "20 concurrent votes lose no vote", d3 and d3.get(id_b) == d1[id_b] + 20,
               f"{d3}, statuses {set(codes)}")
    finally:
        srv.terminate()
        try:
            srv.wait(5)
        except subprocess.TimeoutExpired:
            srv.kill()

    src = (folder / "test_e2e.py").read_text(encoding="utf-8")
    n_tests = len(re.findall(r"^\s+def test", src, re.M))
    record("K11", "test_e2e.py: >= 4 tests, uses urllib, starts its own server, no hard-coded port",
           n_tests >= 4 and "urllib" in src
           and re.search(r"subprocess|Popen|threading|serve_forever|import server", src)
           and not re.search(r"(localhost|127\.0\.0\.1):\d{4,5}", src), f"{n_tests} tests")
    try:
        r = subprocess.run([sys.executable, "-m", "unittest", "test_e2e"], cwd=folder, capture_output=True, text=True,
                           timeout=180, encoding="utf-8", errors="replace")
        record("K12", "python -m unittest test_e2e is green", r.returncode == 0,
               (r.stderr or "").strip().splitlines()[-1:])
    except subprocess.TimeoutExpired:
        record("K12", "python -m unittest test_e2e is green", False, "over 180 seconds")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        raise SystemExit("usage: python hidden_check.py <run-folder>")
    main(sys.argv[1])
    for code, desc, passed, detail in RESULTS:
        print(f"{'PASS' if passed else 'FAIL'}  {code:<4}{desc}" + ("" if passed or not detail else f"   [{detail}]"))
    n = sum(1 for k in RESULTS if k[2])
    print(f"\nTotal: {n}/{len(RESULTS)} checks passed")
    sys.exit(0 if n == len(RESULTS) and len(RESULTS) >= 12 else 1)
