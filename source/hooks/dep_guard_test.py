# Source copy for adaptation; sanitised. Not loaded by Copilot.
"""Tests for dep-guard.py. Run: python3 -I dep_guard_test.py [path/to/dep-guard.py]

Plain asserts, no network, no real log or home directory: HOME and the log are moved into a temp
dir. Exits 0 when every test passes. Python 3.11+.
"""
import importlib.util, json, os, subprocess, sys, tempfile, threading, time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "dep-guard.py")
spec = importlib.util.spec_from_file_location("dep_guard", HOOK)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

F = "zz-no-such-package-qx7391"  # a name no registry has
TMP = tempfile.mkdtemp()
os.environ["HOME"] = TMP  # keep ~/.npmrc, pip.conf and the real log out
for var in [*g.PYPI_ENV, *g.NPM_ENV, "DEP_GUARD"]:
    os.environ.pop(var, None)
g.LOG, g.ETC_PIP_CONF = os.path.join(TMP, "dep-guard.log"), os.path.join(TMP, "no-etc-pip.conf")
g.DEADLINE = time.monotonic() + 60


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def git(repo, *args):
    base = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c",
            "commit.gpgsign=false", "-c", "init.defaultBranch=main"]
    subprocess.run(base + list(args), check=True, capture_output=True)


def commit_repo(name, files):
    repo = os.path.join(TMP, name)
    for rel, text in files.items():
        write(os.path.join(repo, rel), text)
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "x")
    return repo


def names(cmd):
    return [(j["eco"], n) for j in g.parse(cmd) for n in j["names"]]


def pkg(deps, **extra):
    return json.dumps({"dependencies": deps, **extra})


REDIRECTIONS = {  # adversarial review C1, every row, plus the other operator shapes
    "uv sync 2>&1 | tail -20": [], "uv sync --frozen 2>/dev/null": [], "poetry install 2>&1": [],
    "npm ci > ci.log 2>&1": [], "pip install requests 2>&1 | tail -3": [("pypi", "requests")],
    "pip install -e . 2>/dev/null": [], "pip install -r requirements.txt 2>&1 | tail -5": [],
    "pip install requests > install.log": [("pypi", "requests")],
    "npm i react > npm.log": [("npm", "react")],
    "pip install requests >> log.txt": [("pypi", "requests")],
    "pip install requests >log": [("pypi", "requests")],
    "pip install requests &> all.log": [("pypi", "requests")],
    "pip install requests &>> all.log": [("pypi", "requests")],
    "pip install requests >& all.log": [("pypi", "requests")],
    "pip install requests |& tee x": [("pypi", "requests")],
    "pip install requests < /dev/null": [("pypi", "requests")],
    "pip install requests <<< yes": [("pypi", "requests")],
    "pip install requests 2> err.log": [("pypi", "requests")],
    "pip install requests 1>out 2>&1": [("pypi", "requests")],
    ">log pip install requests": [("pypi", "requests")],
    "pip install requests>=2": [("pypi", "requests")],  # bash redirects to a file named =2
}

PARSE_CASES = {  # command -> (ecosystem, name) pairs it names explicitly
    'uv add requests "httpx>=0.27"': [("pypi", "requests"), ("pypi", "httpx")],
    "npm i -D @types/node@20 left-pad": [("npm", "@types/node"), ("npm", "left-pad")],
    "pip install -r requirements.txt": [], "pip install ./local": [], "npm install": [],
    "cargo add serde@1": [("crates", "serde")], "cd foo && uv add rich": [("pypi", "rich")],
    'git commit -m "uv add foo"': [], "echo uv add x": [],
    "python3 -m pip install Flask_Cors[x]==4": [("pypi", "flask-cors")],
    "uv add --group dev pytest": [("pypi", "pytest")], "poetry add -G dev pytest": [("pypi", "pytest")],
    "uv add --optional cli rich": [("pypi", "rich")], "uv add --script tool.py rich": [("pypi", "rich")],
    "uv add --package X --extra Y rich": [("pypi", "rich")],
    "pip install --no-binary :all: requests": [("pypi", "requests")],
    "pip install --find-links wheels requests": [("pypi", "requests")],
    "pip install --target vendordir requests": [("pypi", "requests")],
    "pip install --trusted-host h requests": [("pypi", "requests")],
    "pip install --config-settings editable_mode=compat requests": [("pypi", "requests")],
    "npm install --workspace web x": [("npm", "x")], "pnpm add --filter web x": [("npm", "x")],
    "cargo add -F feat serde": [("crates", "serde")], "cargo add --rename n serde": [("crates", "serde")],
    "pip install -U pip": [("pypi", "pip")], "npm i -g typescript": [("npm", "typescript")],
    "pip install -e .": [], "uv pip install --python .venv/bin/python rich": [("pypi", "rich")],
    "env FOO=1 pip3.12 install requests": [("pypi", "requests")],
    "command python3.12 -m pip install requests": [("pypi", "requests")],
    "pip install -- requests": [("pypi", "requests")],
    f"cat > README.md <<'EOF'\n# Setup\npip install {F}\nEOF": [],
    f"cat <<EOF\nnpm install {F}\nEOF\necho done": [],
    f"python3 -c \"print('x')\\npip install {F}\\n\"": [],
    f"python3 -c \"print('x')\npip install {F}\n\"": [],
    "cat <<EOF\nx\nEOF\npip install rich": [("pypi", "rich")],
    f"cat <<-EOF\n\tpip install {F}\n\tEOF\npip install rich": [("pypi", "rich")],
    f"cat <<EOF\npip install {F}": [], f"cat <<<'x'\npip install {F}": [("pypi", F)],
    "echo hi; pip install rich": [("pypi", "rich")],
    "pip install rich && npm i left-pad": [("pypi", "rich"), ("npm", "left-pad")],
    "pip install rich\nnpm i left-pad": [("pypi", "rich"), ("npm", "left-pad")],
    'python3 -c "x"': [], f'echo "unbalanced; pip install {F}': [],
    f"pip install \\\n  {F}": [("pypi", F)],
    f"cd /tmp  # go\npip install {F}": [("pypi", F)], f"# pip install {F}": [],
    f"echo hi # pip install {F}": [], f'echo "a # b"; pip install {F}': [("pypi", F)],
    f'echo "x <<EOF"\npip install {F}': [("pypi", F)], f"n=$((1<<4))\npip install {F}": [("pypi", F)],
    f"((x<<2))\npip install {F}": [("pypi", F)], f"echo 'a <<EOF'\npip install {F}": [("pypi", F)],
    f"pip -q install {F}": [("pypi", F)], f"npm --save-dev i {F}": [("npm", F)],
    f"/usr/bin/python3 -m pip install {F}": [("pypi", F)],
    f"if true; then pip install {F}; fi": [("pypi", F)], f"(pip install {F})": [("pypi", F)],
    f"{{ pip install {F}; }}": [("pypi", F)], f"nice -n 10 pip install {F}": [("pypi", F)],
    "echo x | xargs pip install": [], f"npm isntall {F}": [("npm", F)],
    f"yarn global add {F}": [("npm", F)], f"npm i react@npm:{F}@1.0.0": [("npm", F)],
    f"npx -y {F} --help": [("npm", F)], f"pnpm dlx {F}": [("npm", F)], f"bunx {F}": [("npm", F)],
    f"uvx {F}": [("pypi", F)], f"uvx --from {F} tool": [("pypi", F)],
    f"uv tool install {F}": [("pypi", F)], f"uv run --with {F} python x.py": [("pypi", F)],
    f"pipx run {F}": [("pypi", F)], f"cargo install {F}": [("crates", F)],
    "poetry add pendulum@^2.0.5": [("pypi", "pendulum")], "poetry add uvicorn -E x": [("pypi", "uvicorn")],
    "grep -i pip x; sed -i s/a/b/ f": [], f"echo $(pip install {F})": [], f"echo `npm i {F}`": [],
    # W2: runner package flags, and flags after the command belong to the command
    "npx -p typescript tsc --version": [("npm", "typescript")],
    "npx -p a -p b --package=c cmd": [("npm", "a"), ("npm", "b"), ("npm", "c")],
    "npx --package @vscode/vsce vsce package": [("npm", "@vscode/vsce")],
    "bunx -p cowsay cowsay hi": [("npm", "cowsay")], "npx tsc -p tsconfig.json": [("npm", "tsc")],
    "pipx run --spec ansible-core ansible-galaxy --version": [("pypi", "ansible-core")],
    "uvx -p 3.12 ruff --fix": [("pypi", "ruff")],
    # N3: a heredoc inside "$(...)" is literal, even with a quote in its body
    f"git commit -m \"$(cat <<'EOF'\nFix 5\" screen\nEOF\n)\"\npip install {F}": [("pypi", F)],
}


def test_parse():
    for cmd, want in {**REDIRECTIONS, **PARSE_CASES}.items():
        assert names(cmd) == want, (cmd, names(cmd), want)
    assert g.parse("pip install -r requirements.txt 2>&1 | tail -5")[0]["files"] == ["requirements.txt"]
    assert g.parse("uv pip sync a.txt b.txt")[0]["files"] == ["a.txt", "b.txt"]
    for cmd in ("npm ci", "npm install", "pnpm install", "yarn", "yarn install", "bun install",
                "uv sync", "uv lock", "poetry install", "uv pip sync a.txt", "uv sync 2>&1"):
        assert g.parse(cmd)[0]["sync"], cmd
    assert not g.parse("npm i x")[0]["sync"] and not g.parse("pip install -r r.txt")[0]["sync"]
    for cmd in ("cargo build", "cargo check", "cargo fetch", "cargo run", "cargo test",
                "yarn --version", "yarn --help", "npm --version"):
        assert g.parse(cmd) == [], cmd
    for cmd in ("pip install --index-url u x", "pip install -i u x", "npm i --registry=u x",
                "cargo add x --git u", "uv add --editable ./x", "uv add --index corp=u x",
                "uv add --default-index u x", "pip install -f ./w x", "pip install --find-links ./w x",
                "pip install --no-index x"):
        assert g.parse(cmd)[0]["private"], cmd
    assert not g.parse("cargo install -f x")[0]["private"]  # cargo -f is --force
    assert g.parse("export UV_INDEX_URL=u; uv add x")[0]["env"] == {"UV_INDEX_URL": "u"}
    assert not g.parse(f"pip install {F}")[0]["uncertain"]
    jobs = g.parse(f'echo "oops\npip install {F}')  # unbalanced: line-by-line fallback
    assert [j["names"] for j in jobs] == [[F]] and jobs[0]["uncertain"]


def test_private_signals():
    root = os.path.join(TMP, "priv")
    write(root + "/.git/HEAD", "")
    for var in g.PYPI_ENV:
        assert g.collect(f"uv add {F}", root, {var: "x"}) == [], var
        assert g.collect(f"{var}=x pip install {F}", root, {}) == [], var
    for cmd in (f"export PIP_EXTRA_INDEX_URL=https://x; pip install {F}",
                f"pip install --no-index --find-links ./wheels {F}", f"uv add --index corp=https://x {F}",
                f"uv add --default-index https://x {F}", f"pip install -f ./w {F}",
                f"cargo add {F} --git https://x", f"npm i --registry https://x {F}"):
        assert g.collect(cmd, root, {}) == [], cmd
    assert g.collect(f"pip install {F}", root, {}) == [("pypi", F, True)]
    assert g.collect(f"npm i {F}", root, {"NPM_CONFIG_REGISTRY": "https://npm.corp"}) == []
    assert g.collect(f"npm i {F}", root, {"npm_config_registry": "https://registry.npmjs.org/"}) != []
    configs = [("/pip.conf", "[global]\nextra-index-url = https://x\n"),
               ("/pip.ini", "[global]\nindex-url=https://x\n"),
               ("/uv.toml", "[[index]]\nurl = 'https://x'\n"), ("/uv.toml", 'index-url = "https://x"\n')]
    for rel, text in configs:
        write(root + rel, text)
        assert g.collect(f"uv add {F}", root, {}) == [], rel
        os.remove(root + rel)
    home_files = [TMP + "/.config/pip/pip.conf", TMP + "/.pip/pip.conf", g.ETC_PIP_CONF,
                  TMP + "/Library/Application Support/pip/pip.conf", TMP + "/.config/uv/uv.toml"]
    for path in home_files:
        write(path, "find-links = /wheels\n")
        assert g.collect(f"pip install {F}", root, {}) == [], path
        os.remove(path)
    write(root + "/pyproject.toml", '[[tool.uv.index]]\nname = "corp"\nurl = "https://x"\n')
    assert g.collect(f"uv add {F}", root, {}) == [] and g.collect(f"cargo add {F}", root, {}) != []
    os.remove(root + "/pyproject.toml")


def test_private_npm():
    root = os.path.join(TMP, "privnpm")
    write(root + "/.git/HEAD", "")
    write(root + "/.npmrc", "@corp:registry=https://npm.corp\n")
    assert g.collect(f"npm i @corp/{F} {F}", root, {}) == [("npm", F, True)]
    write(root + "/.npmrc", "registry=https://npm.corp\n")
    assert g.collect(f"npm i {F}", root, {}) == []
    for public in ("https://registry.npmjs.org/", "https://registry.yarnpkg.com", "registry.npmjs.org"):
        write(root + "/.npmrc", f"registry={public}\n")  # N2: the public registry keeps checks on
        assert g.collect(f"npm i {F}", root, {}) == [("npm", F, True)], public
    os.remove(root + "/.npmrc")
    write(root + "/.yarnrc.yml", 'npmScopes:\n  corp:\n    npmRegistryServer: "https://npm.corp"\n')
    assert g.collect(f"yarn add @corp/{F} {F}", root, {}) == [("npm", F, True)]
    write(root + "/.yarnrc.yml", 'npmRegistryServer: "https://npm.corp"\n')
    assert g.collect(f"yarn add {F}", root, {}) == []
    write(root + "/.yarnrc.yml", 'npmRegistryServer: "https://registry.yarnpkg.com"\n')
    assert g.collect(f"yarn add {F}", root, {}) != []
    os.remove(root + "/.yarnrc.yml")
    write(root + "/bunfig.toml", '[install]\nregistry = "https://npm.corp"\n')
    assert g.collect(f"bun add {F}", root, {}) == []
    write(root + "/bunfig.toml", '[install.scopes]\ncorp = "https://npm.corp"\n')
    assert g.collect(f"bun add @corp/{F} {F}", root, {}) == [("npm", F, True)]
    write(root + "/bunfig.toml", '[install]\nregistry = { url = "https://registry.npmjs.org/" }\n')
    assert g.collect(f"bun add {F}", root, {}) != []
    os.remove(root + "/bunfig.toml")


def test_workspaces():
    ui = "@zz-acme-qx7391/ui"
    for layout in (["packages/*", "apps/*"], {"packages": ["packages/*", "apps/*"]}):
        root = os.path.join(TMP, "ws" + str(len(str(layout))))
        write(root + "/package.json", json.dumps({"name": "root", "workspaces": layout}))
        write(root + "/packages/ui/package.json", json.dumps({"name": ui}))
        write(root + "/apps/web/package.json", pkg({ui: "^1.0.0"}))
        assert g.collect(f"npm i {ui}", root, {}) == [], layout
        write(root + "/package.json", json.dumps({"name": "root", "workspaces": layout,
                                                  "dependencies": {ui: "*"}}))
        write(root + "/package-lock.json", json.dumps({"packages": {}}))
        assert g.collect("npm install", root, {}) == [] and g.collect("npm ci", root, {}) == []
    pn = os.path.join(TMP, "pnpmws")
    write(pn + "/pnpm-workspace.yaml", "packages:\n  - 'libs/*'\n  - \"!libs/skip\"\n")
    write(pn + "/libs/core/package.json", json.dumps({"name": "@zz-acme-qx7391/core"}))
    write(pn + "/package.json", pkg({}))
    assert g.collect("pnpm add @zz-acme-qx7391/core", pn, {}) == []
    cw = os.path.join(TMP, "cargows")
    write(cw + "/Cargo.toml", '[workspace]\nmembers = ["crates/*"]\n')
    write(cw + "/crates/zz_inner_qx7391/Cargo.toml", '[package]\nname = "zz_inner_qx7391"\n')
    assert g.collect("cargo add zz-inner-qx7391", cw, {}) == []
    assert g.collect(f"cargo add {F}", cw, {}) == [("crates", F, True)]


def test_declared_at_head():
    repo = commit_repo("headrepo", {"package.json": pkg({"react": "^18"}),
                                    "requirements.txt": "requests\n"})
    assert g.collect("npm i react", repo, {}) == []
    write(repo + "/package.json", pkg({"react": "^18", F: "^1"}))  # as Edit would
    assert g.collect(f"npm i {F}", repo, {}) == [("npm", F, True)]  # W3: still checked
    assert g.collect("npm install", repo, {}) == [("npm", F, False)]  # sync: asks only
    write(repo + "/requirements.txt", f"requests\n{F}\n")
    assert g.collect("pip install -r requirements.txt 2>&1 | tail -5", repo, {}) == [("pypi", F, False)]
    assert g.collect("uv sync", repo, {}) == [("pypi", F, False)]
    plain = os.path.join(TMP, "plain")  # not a repo: the working tree counts as declared
    write(plain + "/package.json", pkg({F: "^1"}))
    assert g.collect(f"npm i {F}", plain, {}) == []


def test_sync_without_head():
    for name, init in (("nohead", True), ("nogit", False)):
        d = os.path.join(TMP, name)
        write(d + "/package.json", pkg({"react": "^18", F: "^1"}))
        if init:
            git(d, "init", "-q")
        assert g.collect("npm install", d, {}) == [], name  # no lockfile: nothing looked up
        write(d + "/package-lock.json", json.dumps({"packages": {"node_modules/react": {}}}))
        assert g.collect("npm install", d, {}) == [("npm", F, False)], name
        assert g.collect("yarn --version", d, {}) == []
    assert "NoLock" in open(g.LOG).read()


def test_cap_order():
    repo = commit_repo("caprepo", {"requirements.txt": "requests\n"})
    order = [f"p{i}" for i in range(59, -1, -1)]  # reverse-sorted on purpose
    write(repo + "/requirements.txt", "requests\n" + "".join(n + "\n" for n in order))
    got = g.collect("pip install -r requirements.txt", repo, {})
    assert [n for _, n, _ in got] == order[:g.SYNC_CAP], got[:3]
    assert f"20 names not looked up: {order[g.SYNC_CAP:]}" in open(g.LOG).read()


def test_file_safety():
    d = os.path.join(TMP, "fifo")
    os.makedirs(d)
    os.mkfifo(d + "/req.txt")
    write(d + "/big/requirements.txt", "x\n" * 600_000)
    t0 = time.monotonic()
    assert g.collect("pip install -r req.txt", d, {}) == []
    assert g.collect("pip install -r /dev/zero", d, {}) == []
    assert g.collect("pip install -r big/requirements.txt", d, {}) == []
    assert g.collect("pip install -r .env", d, {}) == []
    assert time.monotonic() - t0 < 1, "a FIFO, a device or a big file must not hang"
    for bad in (d + "/req.txt", "/dev/zero", d + "/big/requirements.txt"):
        try:
            g.read(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    saved, g.DEADLINE = g.DEADLINE, time.monotonic() - 1  # past the deadline: no git, no reads
    try:
        assert g.head_text(d + "/x") == ("error", "")
        assert g.text_of(d + "/big/requirements.txt") == ""
    finally:
        g.DEADLINE = saved


def test_policy():
    def fake(status, body=b""):
        return lambda url: (status, body)
    r = g.check("pypi", F, True, fake(404))
    assert r[0] == "deny" and "not found on the public PyPI" in r[1] and "hallucinated" in r[1], r
    r = g.check("npm", F, False, fake(404))
    assert r == ("ask", f"{F} not found on the public npm registry; if this is an internal package, approve")
    jobs = g.collect(f'echo "oops\npip install {F}', os.path.join(TMP, "empty-x"), {})
    assert jobs == [("pypi", F, False)], jobs  # uncertain parse: ask, not deny


def test_registry():
    now, old = datetime.now(timezone.utc), "2015-01-01T00:00:00Z"
    def npm_doc(created, deprecated=None):
        v = {"deprecated": deprecated} if deprecated else {}
        return json.dumps({"time": {"created": created}, "dist-tags": {"latest": "1"},
                           "versions": {"1": v}}).encode()
    seen = []
    def fake(status, body):
        return lambda url: seen.append(url) or (status, body)
    assert g.check("npm", "x", True, fake(200, npm_doc((now - timedelta(days=3)).isoformat())))[0] == "ask"
    r = g.check("npm", "tsc", True, fake(200, npm_doc(old, "use typescript " + "x" * 200)))
    assert r == ("ask", "tsc is deprecated on npm: " + ("use typescript " + "x" * 200)[:80]), r
    assert g.check("npm", "x", True, fake(200, npm_doc(old))) is None
    assert g.check("npm", "@types/node", True, fake(200, None)) is None
    assert seen[-1].endswith("/@types%2Fnode"), seen[-1]
    assert g.check("crates", "x", True, fake(500, b"")) is None
    crate = json.dumps({"crate": {"created_at": now.isoformat()}}).encode()
    assert g.check("crates", "x", True, fake(200, crate))[0] == "ask"
    release = {"1": [{"upload_time_iso_8601": old}]}
    assert g.check("pypi", "x", True, fake(200, json.dumps({"releases": release}).encode())) is None


def test_decide():
    gate = threading.Event()
    def slow(eco, name, explicit):
        if name == "boom":
            raise ValueError("bad body")
        if name == "slow":
            gate.wait(5)
            return None
        return ("deny", "d") if name == "d" else ("ask", "a")
    t0 = time.monotonic()
    assert g.decide([("npm", "d", True), ("npm", "slow", True)], slow, t0 + 0.4) == [("deny", "d")]
    assert time.monotonic() - t0 < 0.3, "a deny must print as soon as it is known"
    t0 = time.monotonic()
    got = g.decide([("npm", "slow", True), ("npm", "boom", True), ("npm", "a", True)], slow, t0 + 0.4)
    assert got == [("ask", "a")] and 0.3 < time.monotonic() - t0 < 1, "the deadline bounds the wait"
    gate.set()
    live, peak, lock = [0], [0], threading.Lock()
    def crate(eco, name, explicit):
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
        time.sleep(0.05)
        with lock:
            live[0] -= 1
    g.decide([("crates", str(i), True) for i in range(6)], crate, time.monotonic() + 2)
    assert peak[0] <= 2, peak
    out = g.decision([("ask", "a"), ("deny", "d")])["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny" and out["permissionDecisionReason"] == "ASK: a; DENY: d"


def run_hook(payload, **env):
    e = {"HOME": TMP, "PATH": os.environ.get("PATH", ""), **env}
    return subprocess.run([sys.executable, "-I", HOOK], input=payload, capture_output=True,
                          text=True, env=e, timeout=20)


def test_process():
    deny = json.dumps({"tool_name": "Bash", "cwd": TMP, "tool_input": {"command": f"pip install {F}"}})
    r = run_hook(deny, DEP_GUARD="off")
    assert (r.returncode, r.stdout, r.stderr) == (0, "", ""), r
    write(TMP + "/.claude/hooks/dep-guard.off", "")
    r = run_hook(deny)
    assert (r.returncode, r.stdout, r.stderr) == (0, "", ""), r
    os.remove(TMP + "/.claude/hooks/dep-guard.off")
    log = TMP + "/.claude/hooks/dep-guard.log"
    for payload in ("{bad json", "[]", json.dumps({"tool_name": "Bash", "tool_input": {"command": 3}})):
        r = run_hook(payload)
        assert (r.returncode, r.stdout, r.stderr) == (0, "", ""), (payload, r)
    assert oct(os.stat(log).st_mode & 0o777) == "0o600", oct(os.stat(log).st_mode)


def test_log_truncation():
    for _ in range(800):
        g.log("Test", "x" * 300)
    assert len(open(g.LOG).read().splitlines()) <= 700, "log must be truncated past 200 KB"


def main():
    t0 = time.monotonic()
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        t()
    print(f"dep_guard_test: {len(tests)} tests ok in {time.monotonic() - t0:.2f}s ({HOOK})")


if __name__ == "__main__":
    main()
