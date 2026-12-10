#!/usr/bin/env python3
# Source copy for adaptation; sanitised. Not loaded by Copilot.
"""PreToolUse hook: check packages named in Bash install commands against PyPI, npm and crates.io.

Needs Python 3.11+ (tomllib); the client's hook settings run it as `python3 -I`.
stdin: hook JSON. stdout: one permissionDecision (deny|ask) or nothing. Always exits 0; an
unexpected error fails open and appends one line to dep-guard.log. Heavy modules are imported
inside the functions that use them, so a command naming no package manager costs only startup.

Policy. DENY only a name that is an explicit target of a plain install or runner command
(`pip install N`, `uv add N`, `npm i N`, `npx N`, `cargo add N`, ...) that the public registry
does not know, when no private-index or workspace signal applies. A 404 for any other name (one
read from a manifest at a sync-style install, or from a command parsed only line by line) is an
ASK, and so are names under 30 days old and names deprecated on npm. A parsing or detection gap
must only ever miss a check or ask, never hard-block.

Kill switch: env DEP_GUARD=off, or the file ~/.claude/hooks/dep-guard.off.

Known misses (commands not parsed, so never checked): `case ... in` arms, `! cmd`, `$(...)` and
backtick substitutions, `bash -c "..."`, `sudo -u user`, `npm exec`/`npm x`, `cargo +nightly`.
Tests: dep_guard_test.py next to this file (`dep-guard.py --selftest` runs it).
"""
import json, os, re, stat, sys, time
from functools import cached_property

START = time.monotonic()
LOG = os.path.expanduser("~/.claude/hooks/dep-guard.log")
TRIGGERS = ("pip", "uv", "npm", "npx", "pnpm", "yarn", "bun", "cargo", "poetry", "pipx", "python")
DEADLINE_S, MAX_BODY, MAX_FILE, MAX_AGE_DAYS, SYNC_CAP = 9.0, 2_000_000, 1_000_000, 30, 40
DEADLINE = START + DEADLINE_S  # tests replace this with a short one
WRAPPERS = {"sudo", "env", "command", "time", "nice", "nohup", "exec", "rtk", "xargs",
            "if", "then", "else", "do", "while", "{"}
# Per-manager flags that take no value; any other flag takes the next token as its value. A
# boolean flag missing here swallows the name after it (a missed check). A value-taking flag
# listed here by mistake would leave its value among the names, which can deny, so list only
# flags known to take no value.
_COMMON = {"-q", "--quiet", "-v", "--verbose", "-h", "--help", "-y", "--yes", "--dry-run",
           "--force", "--offline", "--frozen", "--locked", "--no-cache"}
_PY = _COMMON | {"-U", "--upgrade", "--pre", "--user", "--no-deps", "--no-cache-dir", "-I",
                 "--ignore-installed", "--force-reinstall", "--break-system-packages", "--system",
                 "--no-build-isolation", "--require-hashes", "--no-index", "--isolated",
                 "--native-tls", "--dev", "--no-sync", "--no-install-project", "--raw",
                 "--raw-sources", "--all-extras", "--no-dev", "--editable", "--reinstall"}
_JS = _COMMON | {"-D", "--save-dev", "-S", "--save", "-E", "--save-exact", "--exact", "-O",
                 "--save-optional", "--optional", "--save-peer", "--peer", "-P", "--save-prod",
                 "-g", "--global", "--no-save", "--legacy-peer-deps", "--ignore-scripts",
                 "--prefer-offline", "--prefer-online", "--no-audit", "--no-fund", "--dev",
                 "--frozen-lockfile", "--production", "-T", "--tilde", "-W",
                 "--ignore-workspace-root-check"}
BOOL = {"pip": _PY, "uv": _PY, "uvx": _PY, "npm": _JS, "npx": _JS, "yarn": _JS, "bunx": _JS,
        "bun": _JS | {"-d", "-p"}, "pnpm": _JS | {"-w", "--workspace-root"},
        "pipx": _COMMON | {"-f", "--include-deps", "--system-site-packages", "--global"},
        # poetry's -E/--extras takes a value; for npm/yarn/pnpm -E is --save-exact
        "poetry": _COMMON | {"-D", "--dev", "--lock", "--allow-prereleases", "-e", "--editable",
                             "-n", "--no-interaction", "--no-root", "--sync", "--all-extras"},
        "cargo": _COMMON | {"--dev", "--build", "--no-default-features", "--all-features",
                            "--optional", "--no-optional", "-f", "--debug", "--no-track"}}
NPM_INSTALL = ("install", "i", "in", "ins", "inst", "add", "isnt", "isntall")
ACTIONS = {  # (manager, verb) -> (ecosystem, kind); kind is add | run | with | files | sync
    ("pip", "install"): ("pypi", "add"), ("uv", "add"): ("pypi", "add"),
    ("uv", "pip install"): ("pypi", "add"), ("uv", "pip sync"): ("pypi", "files"),
    ("uv", "sync"): ("pypi", "sync"), ("uv", "lock"): ("pypi", "sync"),
    ("uv", "tool install"): ("pypi", "run"), ("uv", "tool run"): ("pypi", "run"),
    ("uvx", ""): ("pypi", "run"), ("uv", "run"): ("pypi", "with"),
    ("poetry", "add"): ("pypi", "add"), ("poetry", "install"): ("pypi", "sync"),
    ("pipx", "install"): ("pypi", "add"), ("pipx", "run"): ("pypi", "run"),
    **{("npm", v): ("npm", "add") for v in NPM_INSTALL}, ("npm", "ci"): ("npm", "sync"),
    **{("pnpm", v): ("npm", "add") for v in ("add", "install", "i")},
    **{("bun", v): ("npm", "add") for v in ("add", "install", "i")},
    ("pnpm", "dlx"): ("npm", "run"), ("npx", ""): ("npm", "run"), ("bunx", ""): ("npm", "run"),
    ("yarn", "add"): ("npm", "add"), ("yarn", "global add"): ("npm", "add"),
    ("yarn", ""): ("npm", "sync"), ("yarn", "install"): ("npm", "sync"),
    ("cargo", "add"): ("crates", "add"), ("cargo", "install"): ("crates", "run")}
MANAGERS = {m for m, _ in ACTIONS}
VERBLESS, TWO_WORD = {"npx", "bunx", "uvx"}, {("uv", "pip"), ("uv", "tool"), ("yarn", "global")}
# Runners take their package from these flags when given, else from the first positional; every
# token after that positional belongs to the command being run (`npx tsc -p tsconfig.json`).
RUNNER_FLAGS = {"npx": ("-p", "--package"), "bunx": ("-p", "--package"), "pnpm": ("--package",),
                "pipx": ("--spec",), "uvx": ("--from",), "uv": ("--from",), "cargo": ()}
STOP_AT_COMMAND = {("npx", ""), ("bunx", ""), ("uvx", ""), ("pnpm", "dlx"), ("pipx", "run"),
                   ("uv", "tool run")}
PRIVATE_FLAGS = {"pypi": {"--index-url", "-i", "--extra-index-url", "--index", "--default-index",
                          "-f", "--find-links", "--no-index", "--editable", "--git", "--path"},
                 "npm": {"--registry"}, "crates": {"--git", "--path", "--registry", "--index"}}
PYPI_ENV = ("PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "PIP_FIND_LINKS", "PIP_NO_INDEX",
            "PIP_CONFIG_FILE", "UV_INDEX_URL", "UV_INDEX", "UV_EXTRA_INDEX_URL", "UV_FIND_LINKS",
            "UV_DEFAULT_INDEX")
NPM_ENV = ("NPM_CONFIG_REGISTRY", "npm_config_registry")
PUBLIC_NPM = {"registry.npmjs.org", "registry.yarnpkg.com"}
ETC_PIP_CONF = "/etc/pip.conf"
FILES = {"pypi": ("pyproject.toml", "uv.lock", "poetry.lock", "requirements*.txt"),
         "npm": ("package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock"),
         "crates": ("Cargo.toml", "Cargo.lock")}
LOCKS = {"pypi": ("uv.lock", "poetry.lock"),
         "npm": ("package-lock.json", "pnpm-lock.yaml", "yarn.lock"), "crates": ("Cargo.lock",)}
SYNC_FILES = {"pypi": ("pyproject.toml", "requirements*.txt"), "npm": ("package.json",),
              "crates": ("Cargo.toml",)}
TEXT_LOCKS = ("pnpm-lock.yaml", "yarn.lock")
NON_REGISTRY = {"git", "path", "url", "source", "registry", "workspace"}
MAX_MEMBERS = 500
VALID = {"pypi": r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}",
         "npm": r"(@[a-z0-9~-][a-z0-9._~-]*/)?[a-z0-9~-][a-z0-9._~-]{0,213}",
         "crates": r"[A-Za-z][A-Za-z0-9_-]{0,63}"}
REGISTRY = {"pypi": ("PyPI", "https://pypi.org/pypi/{}/json"),
            "npm": ("npm registry", "https://registry.npmjs.org/{}"),
            "crates": ("crates.io", "https://crates.io/api/v1/crates/{}")}
SEPS = ("&&", "||", ";;", "|&", ";", "&", "|", "\n", "(", ")")
REDIRS = ("&>>", "&>", ">>", ">&", ">|", "<<<", "<<-", "<<", "<&", "<>", ">", "<")
PIP_INDEX = re.compile(r"(?m)^\s*(\[\[index\]\]|(extra[-_])?index([-_]url)?\s*=|find[-_]links\s*="
                       r"|no[-_]index\s*=)")
PYPROJECT_INDEX = re.compile(r"(?m)\[\[?tool\.(uv\.index|poetry\.source)\]\]?"
                             r"|^\s*(extra-)?index-url\s*=|^\s*find-links\s*=")


def log(kind, msg=""):
    """Append one line to the log; keep the last 100 lines once it passes 200 KB. Never raises."""
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {kind} {' '.join(str(msg).split())[:500]}\n")
        if os.path.getsize(LOG) > 200_000:
            with open(LOG, encoding="utf-8", errors="replace") as f:
                tail = f.readlines()[-100:]
            with open(LOG, "w", encoding="utf-8") as f:
                f.writelines(tail)
    except OSError:
        pass


def safe(fn, *args, default=frozenset()):
    """Run one manifest read or parse; a bad input is logged and skipped, never fatal."""
    try:
        return fn(*args)
    except Exception as e:
        log(type(e).__name__, f"{fn.__name__}{args[:1]}: {e}")
        return default


def pep503(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def key(eco, name):
    """The form registries compare names in."""
    if eco == "pypi":
        return pep503(name)
    if eco == "crates":
        return name.lower().replace("_", "-")
    return name


def is_local(arg):
    return (arg[0] in "./~" or "://" in arg or arg.startswith(("git+", "file:", "workspace:"))
            or arg.endswith((".whl", ".tar.gz", ".tgz")))


def normalise(eco, arg):
    if eco == "pypi":
        return pep503(re.split(r"[\[=<>!~;@\s]", arg, maxsplit=1)[0].strip())
    if eco == "npm":
        arg = arg.split("@npm:", 1)[-1]  # alias spec react@npm:real installs real
    scope = "@" if arg.startswith("@") else ""  # keep a leading @scope/
    return scope + arg[len(scope):].split("@", 1)[0]


# ---------------------------------------------------------------- shell lexing

def arith_end(text, i):
    """Index after the parenthesised group that opens at text[i]."""
    depth = 0
    for j in range(i, len(text)):
        depth += {"(": 1, ")": -1}.get(text[j], 0)
        if depth == 0:
            return j + 1
    return len(text)


def skip_bodies(text, i, pending):
    """Skip heredoc bodies from index i; return the index after the last delimiter line."""
    for delim, tabs in pending:
        while i < len(text):
            j = text.find("\n", i)
            j = len(text) if j < 0 else j
            line, i = text[i:j], j + 1
            if (line.lstrip("\t") if tabs else line) == delim:
                break
    return min(i, len(text))


def substitution_end(text, i):
    """Index after a $((..)), ((..)), $(..) or `..` starting at i; None if none starts there."""
    if text.startswith("$((", i):
        return arith_end(text, i + 1)
    if text.startswith("((", i):
        return arith_end(text, i)
    if text.startswith("$(", i):
        return Lexer(text).run(i + 2, nested=True)  # its heredocs and quotes are consumed too
    if text[i] == "`":
        j = i + 1
        while j < len(text) and text[j] != "`":
            j += 2 if text[j] == "\\" else 1
        if j >= len(text):
            raise ValueError("unbalanced `")
        return j + 1
    return None


def dquote(text, i):
    """Read a double-quoted string whose body starts at i; return (value, index after the quote)."""
    out = []
    while i < len(text):
        c = text[i]
        if c == '"':
            return "".join(out), i + 1
        if c == "\\":
            nxt = text[i + 1:i + 2]
            out.append(nxt if nxt in ('"', "\\", "$", "`") else c + nxt)
            i += 2
            continue
        j = substitution_end(text, i) if c in "$`" else None
        out.append(text[i:j] if j else c)
        i = j or i + 1
    raise ValueError('unbalanced "')


class Lexer:
    """Split shell text into simple commands (lists of words). Quotes and escapes are resolved;
    comments, redirections with their targets, heredoc bodies and the contents of $(...), `...`
    and $((...)) are consumed and never reach a command. Raises ValueError when unbalanced."""

    def __init__(self, text):
        self.t, self.segs, self.words, self.word = text, [], [], None  # word None: not in a word
        self.redir, self.pending, self.depth = "", [], 0

    def add(self, s):
        if self.word is None:
            self.word = []
        self.word.append(s)

    def flush(self):
        """End the current word: keep it, or use it as a redirection target or heredoc delimiter."""
        if self.word is None:
            return
        w, self.word = "".join(self.word), None
        if self.redir in ("<<", "<<-"):
            self.pending.append((w, self.redir == "<<-"))
        elif not self.redir:
            self.words.append(w)
        self.redir = ""

    def end_segment(self):
        self.flush()
        self.redir = ""
        if self.words:
            self.segs.append(self.words)
        self.words = []

    def piece(self, i):
        """Consume a quoted string, escape or substitution at i into the current word."""
        t = self.t
        if t[i] == "\\":
            self.add(t[i + 1:i + 2])
            return i + 2
        if t[i] == "'":
            j = t.find("'", i + 1)
            if j < 0:
                raise ValueError("unbalanced '")
            self.add(t[i + 1:j])
            return j + 1
        if t[i] == '"':
            value, j = dquote(t, i + 1)
            self.add(value)
            return j
        j = substitution_end(t, i) or i + 1  # a lone $ is an ordinary character
        self.add(t[i:j])
        return j

    def redirect(self, i):
        """Consume a redirection operator; the next word is its target (or heredoc delimiter)."""
        if self.word is not None and "".join(self.word).isdigit():
            self.word = None  # the fd number in 2>&1 or 2>/dev/null
        self.flush()
        op = next(o for o in REDIRS if self.t.startswith(o, i))
        self.redir = op if op in ("<<", "<<-") else ">"
        return i + len(op)

    def separator(self, i):
        op = next(o for o in SEPS if self.t.startswith(o, i))
        self.depth += (op == "(") - (op == ")")
        self.end_segment()
        i += len(op)
        if op == "\n" and self.pending:
            i, self.pending = skip_bodies(self.t, i, self.pending), []
        return i

    def run(self, i=0, nested=False):
        """Lex from i. Top level: return the end index (segments in self.segs). nested: stop at
        the `)` that closes a $( and return the index after it."""
        t = self.t
        while i < len(t):
            c = t[i]
            if c in " \t\r":
                self.flush()
                i += 1
            elif c in "'\"`\\$" or (t.startswith("((", i) and self.word is None):
                i = self.piece(i)
            elif c == "#" and self.word is None:
                j = t.find("\n", i)
                i = len(t) if j < 0 else j
            elif c in "<>" or t.startswith("&>", i):
                i = self.redirect(i)
            elif nested and c == ")" and self.depth == 0:
                self.end_segment()
                return i + 1
            elif c in ";&|\n()":
                i = self.separator(i)
            else:
                self.add(c)
                i += 1
        if nested:
            raise ValueError("unclosed $(")
        self.end_segment()
        return i


def lex(text):
    lexer = Lexer(text)
    lexer.run()
    return lexer.segs


def lex_lines(text):
    """Fallback for unbalanced input: lex each physical line alone, skipping lines that fail."""
    segs = []
    for line in text.split("\n"):
        try:
            segs += lex(line)
        except ValueError:
            continue
    return segs


# ---------------------------------------------------------------- command parsing

def skip_prefix(toks, env):
    """Drop wrappers, shell keywords and VAR=val assignments (recorded in env)."""
    wrapped = False
    while toks:
        m = re.match(r"([A-Za-z_]\w*)=(.*)", toks[0], re.S)
        if toks[0] in WRAPPERS:
            wrapped = True
        elif m:
            env[m[1]] = m[2]
        elif not (wrapped and (toks[0].startswith("-") or toks[0].isdigit())):
            break  # wrapper options such as `nice -n 10` or `time -p` are skipped above
        toks = toks[1:]
    return toks


def manager(tok):
    base = os.path.basename(tok)
    if re.fullmatch(r"pip3?(\.\d+)?", base):
        return "pip"
    if re.fullmatch(r"python3?(\.\d+)?", base):
        return "python"
    return base if base in MANAGERS else None


def split_args(mgr, args, stop_at_command=False):
    """Return (positionals, {flag: [values]}) using the manager's boolean-flag set. With
    stop_at_command, every token after the first positional is positional too."""
    pos, vals, skip, ended = [], {}, None, False
    for a in args:
        if skip:
            vals[skip].append(a)
            skip = None
        elif a == "--" and not ended:
            ended = True
        elif ended or not a.startswith("-") or a == "-":
            pos.append(a)
            ended = ended or stop_at_command
        else:
            flag, eq, value = a.partition("=")
            vals.setdefault(flag, []).extend([value] if eq else [])
            skip = None if eq or a in BOOL[mgr] else flag
    return pos, vals


def find_verb(mgr, toks):
    """Return (verb, index after it); verb None for a flag-only call such as `yarn --version`."""
    if mgr in VERBLESS:
        return "", 1
    i = 1
    while i < len(toks) and toks[i].startswith("-"):  # global options before the verb
        i += 1 if "=" in toks[i] or toks[i] in BOOL[mgr] else 2
    if i >= len(toks):
        return ("" if len(toks) == 1 else None), i
    verb, i = toks[i], i + 1
    if (mgr, verb) in TWO_WORD and i < len(toks):
        verb, i = verb + " " + toks[i], i + 1
    return verb, i


def runner_names(mgr, pos, vals):
    flagged = [v for f in RUNNER_FLAGS.get(mgr, ()) for v in vals.get(f, [])]
    if mgr in ("pipx", "uvx", "uv"):
        flagged = flagged[:1]
    return flagged or pos[:1]


def parse_segment(toks):
    """Return a job dict for one install-like command, or None."""
    mgr = manager(toks[0]) if toks else None
    if mgr == "python":
        mgr, toks = ("pip", toks[2:]) if toks[1:3] == ["-m", "pip"] else (None, toks)
    if mgr is None:
        return None
    verb, i = find_verb(mgr, toks)
    if (mgr, verb) not in ACTIONS:
        return None
    eco, kind = ACTIONS[mgr, verb]
    pos, vals = split_args(mgr, toks[i:], (mgr, verb) in STOP_AT_COMMAND)
    files = vals.get("-r", []) + vals.get("--requirement", [])
    args = pos
    if kind == "files":
        files, args = pos, []
    elif kind == "with":
        args = [n for v in vals.get("--with", []) for n in v.split(",")]
    elif kind == "run":
        args = runner_names(mgr, pos, vals)
    names = [normalise(eco, a) for a in args if a and not is_local(a)]
    names = [n for n in names if n]
    no_args_install = kind == "add" and eco == "npm" and not names  # `npm install`, `pnpm i`
    return {"eco": eco, "names": names, "files": files,
            "sync": kind in ("sync", "files") or no_args_install,
            "npx": mgr in ("npx", "bunx"), "private": bool(PRIVATE_FLAGS[eco] & vals.keys())}


def parse(command):
    """Return one job per install-like segment, with the `cd` path, its env, and `uncertain`
    when the command only parsed line by line (its names may ask, never deny)."""
    text = command.replace("\\\n", "")
    try:
        segs, uncertain = lex(text), False
    except ValueError:
        segs, uncertain = lex_lines(text), True
    jobs, cd, exported = [], "", {}
    for toks in segs:
        env = {}
        toks = skip_prefix(toks, env)
        if toks[:1] == ["export"]:
            skip_prefix(toks[1:], exported)
        elif len(toks) > 1 and toks[0] == "cd":
            cd = os.path.join(cd, os.path.expanduser(toks[1]))
        else:
            job = parse_segment(toks)
            if job:
                jobs.append({**job, "cd": cd, "env": {**exported, **env}, "uncertain": uncertain})
    return jobs


# ---------------------------------------------------------------- files

def up(d, stop_at_git=True):
    """Yield d and its ancestors, stopping after the first directory that holds .git."""
    d = os.path.abspath(d)
    while True:
        yield d
        if (stop_at_git and os.path.exists(os.path.join(d, ".git"))) or os.path.dirname(d) == d:
            return
        d = os.path.dirname(d)


def files_in(d, patterns):
    import glob
    return [f for p in patterns for f in sorted(glob.glob(os.path.join(glob.escape(d), p)))
            if os.path.isfile(f)]


def read(path):
    """A regular file's text, at most MAX_FILE bytes; FIFOs, devices and late reads raise."""
    if time.monotonic() >= DEADLINE:
        raise TimeoutError("deadline passed")
    st = os.stat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_FILE:
        raise ValueError("not a regular file of at most 1 MB")
    with open(path, "rb") as f:
        return f.read(MAX_FILE).decode("utf-8", "replace")


def text_of(path):
    return safe(read, path, default="") if os.path.isfile(path) else ""


def req_name(spec):
    m = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", spec)
    return m[1] if m else None


def ordered(names):
    return list(dict.fromkeys(n for n in names if n))


def requirements_names(text):
    names = []
    for line in text.splitlines():
        line = re.sub(r"(^|\s)#.*", "", line).strip()
        if re.match(r"(-i|--index-url|--extra-index-url|-f|--find-links)\b", line):
            return []  # a private index serves this file: nothing to check publicly
        if line and not line.startswith("-") and "@" not in line and not is_local(line):
            names.append(req_name(line))
    return ordered(names)


def pyproject_names(d):
    project, tool = d.get("project", {}), d.get("tool", {})
    poetry, uv = tool.get("poetry", {}), tool.get("uv", {})
    specs = list(project.get("dependencies", [])) + list(uv.get("dev-dependencies", []))
    for group in [*project.get("optional-dependencies", {}).values(),
                  *d.get("dependency-groups", {}).values()]:
        specs += [s for s in group if isinstance(s, str)]  # skips {include-group = ...}
    tables = [poetry.get("dependencies", {}), poetry.get("dev-dependencies", {})]
    tables += [g.get("dependencies", {}) for g in poetry.get("group", {}).values()]
    names = [req_name(s) for s in specs if "@" not in s]  # `name @ url` is a direct reference
    names += [k for t in tables for k, v in t.items()
              if not (isinstance(v, dict) and v.keys() & NON_REGISTRY)]
    sources = {pep503(s) for s in uv.get("sources", {})}
    return [n for n in ordered(names) if n != "python" and pep503(n) not in sources]


def cargo_names(d):
    kinds = ("dependencies", "dev-dependencies", "build-dependencies")
    tables = [d.get(k, {}) for k in kinds]
    tables += [t.get(k, {}) for t in d.get("target", {}).values() for k in kinds]
    names = []
    for table in tables:
        for name, v in table.items():
            if isinstance(v, dict):
                if v.keys() & NON_REGISTRY:
                    continue
                name = v.get("package", name)  # `alias = { package = "real" }` fetches real
            names.append(name)
    return ordered(names)


def package_json_names(d):
    names = []
    for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        for name, v in (d.get(section) or {}).items():
            v = v if isinstance(v, str) else ""
            if v.startswith("npm:"):
                names.append(normalise("npm", v[4:]))
            elif ":" not in v and "/" not in v:  # file:, git+, github:, link:, workspace:, user/repo
                names.append(name)
    return ordered(names)


def manifest_names(path, text):
    """Registry names a manifest or lockfile declares, in file order; git/path sources left out."""
    import tomllib
    base = os.path.basename(path)
    if base in ("uv.lock", "poetry.lock", "Cargo.lock"):
        return ordered(p["name"] for p in tomllib.loads(text).get("package", []))
    if base == "pyproject.toml":
        return pyproject_names(tomllib.loads(text))
    if base == "Cargo.toml":
        return cargo_names(tomllib.loads(text))
    if base == "package.json":
        return package_json_names(json.loads(text))
    if base == "package-lock.json":
        d = json.loads(text)
        return ordered([k.rsplit("node_modules/", 1)[1] for k in d.get("packages", {})
                        if "node_modules/" in k] + list(d.get("dependencies", {})))
    return requirements_names(text)  # requirements*.txt or any `-r` file


def head_text(path):
    """('tracked', text at HEAD) | ('absent', '') when untracked, no HEAD or not a repo |
    ('error', '') when git is missing, fails or runs out of time."""
    import subprocess
    left = DEADLINE - time.monotonic()
    if left <= 0:
        return "error", ""
    d, base = os.path.split(path)
    try:
        r = subprocess.run(["git", "-C", d, "show", "HEAD:./" + base], capture_output=True,
                           timeout=left)
    except (OSError, subprocess.SubprocessError) as e:
        log(type(e).__name__, f"git show {path}: {e}")
        return "error", ""
    if r.returncode:
        return "absent", ""
    if len(r.stdout) > MAX_FILE:
        return "error", ""
    return "tracked", r.stdout.decode("utf-8", "replace")


def pnpm_globs(text):
    globs, inside = [], False
    for line in text.splitlines():
        item = re.match(r"\s*-\s*['\"]?([^'\"#\s]+)", line)
        if re.match(r"packages\s*:", line):
            inside = True
        elif inside and item:
            globs.append(item[1])
        elif line.strip() and not line[0].isspace():
            inside = False
    return globs


def member_names(root, globs, manifest):
    """Package names of workspace members matching globs under root (one level per `*`)."""
    import glob, tomllib
    names = set()
    for g in globs[:MAX_MEMBERS]:
        if not isinstance(g, str) or g.startswith("!"):
            continue
        for m in glob.glob(os.path.join(glob.escape(root), g, manifest))[:MAX_MEMBERS]:
            text = text_of(m)
            if not text or "node_modules" in m:
                continue
            if manifest == "package.json":
                d = safe(json.loads, text, default={})
                names.add(d.get("name") if isinstance(d, dict) else None)
            else:
                names.add(safe(tomllib.loads, text, default={}).get("package", {}).get("name"))
    return names - {None, ""}


def workspace_globs(eco, d):
    """Member globs declared in directory d: package.json workspaces, pnpm-workspace.yaml,
    Cargo.toml [workspace] members."""
    import tomllib
    if eco == "npm":
        pj = safe(json.loads, text_of(os.path.join(d, "package.json")) or "{}", default={})
        ws = pj.get("workspaces") if isinstance(pj, dict) else None
        ws = ws.get("packages") if isinstance(ws, dict) else ws
        return (ws if isinstance(ws, list) else []) + pnpm_globs(
            text_of(os.path.join(d, "pnpm-workspace.yaml")))
    if eco == "crates":
        ct = safe(tomllib.loads, text_of(os.path.join(d, "Cargo.toml")), default={})
        members = ct.get("workspace", {}).get("members", [])
        return members if isinstance(members, list) else []
    return []


def public_npm(value):
    """True when a registry setting names the public npm registry (so checks stay on)."""
    from urllib.parse import urlsplit
    v = value.strip().strip("'\"")
    try:
        host = urlsplit(v if "://" in v else "//" + v).hostname
    except ValueError:
        return False
    return host in PUBLIC_NPM


def npm_config_private(name, configs):
    """True when an .npmrc, .yarnrc.yml or bunfig.toml points name at a non-public registry."""
    scope = name.split("/")[0][1:] if name.startswith("@") else None
    for kind, text in configs:
        if kind == "npmrc":
            for m in re.finditer(r"(?m)^\s*(?:@([^:\s]+):)?registry\s*=\s*(\S+)", text):
                if (m[1] is None or m[1] == scope) and not public_npm(m[2]):
                    return True
        elif kind == "yarnrc":
            m = re.search(r"(?m)^npmRegistryServer\s*:\s*(\S+)", text)  # top level only
            if (m and not public_npm(m[1])) or (scope and "npmScopes" in text and re.search(
                    rf"(?m)^\s+['\"]?@?{re.escape(scope)}['\"]?\s*:", text)):
                return True
        else:  # bunfig.toml
            for m in re.finditer(r"(?m)^\s*registry\s*=\s*(.+)$", text):
                urls = re.findall(r"[a-z]+://[^\s\"',}]+", m[1]) or [m[1]]
                if not all(public_npm(u) for u in urls):
                    return True
            if scope and "[install.scopes]" in text and re.search(
                    rf"(?m)^\s*['\"]?@?{re.escape(scope)}['\"]?\s*=", text):
                return True
    return False


def env_private(eco, env):
    """True when an env var points the installer at another index or registry."""
    if eco == "pypi":
        return any(env.get(v) for v in PYPI_ENV)
    if eco == "npm":
        return any(env.get(v) and not public_npm(env[v]) for v in NPM_ENV)
    return False


class Project:
    """What the manifests from one directory up to its repo root say for one ecosystem. Each
    part is read on first use and then reused across segments."""

    def __init__(self, eco, where):
        self.eco, self.where = eco, where
        self.dirs = list(up(where))
        self.in_git = os.path.exists(os.path.join(self.dirs[-1], ".git"))

    def files(self, patterns):
        return [f for d in self.dirs for f in files_in(d, patterns)]

    def head_or_tree(self, path):
        """Text at HEAD when the file is tracked; the working tree otherwise (fail open)."""
        if self.in_git:
            status, text = head_text(path)
            if status == "tracked":
                return text
        return safe(read, path, default="")

    def names_and_texts(self, paths, text_fn):
        names, texts = set(), []
        for f in paths:
            text = text_fn(f)
            if os.path.basename(f) in TEXT_LOCKS:
                texts.append(text)
            elif text:
                names |= {key(self.eco, n) for n in safe(manifest_names, f, text)}
        return names, texts

    @cached_property
    def declared(self):
        """(keyed names, text-lock texts) as committed: a name only in the working tree (just
        written by Edit) is not declared, so an explicit install of it is still checked."""
        return self.names_and_texts(self.files(FILES[self.eco]), self.head_or_tree)

    @cached_property
    def lock(self):
        """Names in the working-tree lockfiles, or None when there is no lockfile."""
        paths = self.files(LOCKS[self.eco])
        return self.names_and_texts(paths, lambda f: safe(read, f, default="")) if paths else None

    @cached_property
    def internal(self):
        """Keyed names of workspace members (npm/pnpm/yarn workspaces, Cargo workspace)."""
        names = set()
        for d in self.dirs:
            globs = workspace_globs(self.eco, d)
            manifest = "Cargo.toml" if self.eco == "crates" else "package.json"
            names |= {key(self.eco, n) for n in member_names(d, globs, manifest)} if globs else set()
        return names

    def known(self, name):
        return is_declared(self.eco, name, self.declared) or key(self.eco, name) in self.internal

    @cached_property
    def pypi_index(self):
        """True when pip.conf/pip.ini, uv.toml or pyproject.toml names another index."""
        home = os.path.expanduser("~")
        paths = [os.path.join(d, f) for d in self.dirs for f in ("pip.conf", "pip.ini", "uv.toml")]
        paths += [home + "/.config/pip/pip.conf", home + "/.pip/pip.conf",
                  home + "/Library/Application Support/pip/pip.conf", ETC_PIP_CONF,
                  home + "/.config/uv/uv.toml"]
        if any(PIP_INDEX.search(text_of(p)) for p in paths):
            return True
        return any(PYPROJECT_INDEX.search(text_of(os.path.join(d, "pyproject.toml")))
                   for d in self.dirs)

    @cached_property
    def npm_configs(self):
        home = os.path.expanduser("~")
        dirs = list(up(self.where, False)) + [home]
        found = [(kind, text_of(os.path.join(d, f))) for d in dirs
                 for kind, f in (("npmrc", ".npmrc"), ("yarnrc", ".yarnrc.yml"),
                                 ("bunfig", "bunfig.toml"))]
        found.append(("bunfig", text_of(os.path.join(home, ".bunfig.toml"))))
        return [(kind, text) for kind, text in found if text]

    def private(self, name):
        """True when a private index or registry from config files may serve name."""
        if self.eco == "pypi":
            return self.pypi_index
        if self.eco == "npm":
            return npm_config_private(name, self.npm_configs)
        return False


def is_declared(eco, name, decl):
    lock_entry = r"(?m)^\s*['\"]?/?" + re.escape(name) + r"(?=[@:'\"\s])"
    return key(eco, name) in decl[0] or any(re.search(lock_entry, t) for t in decl[1])


def sync_files(job, where):
    """Manifests a sync-style command reads: the named -r files (*.txt, *.in), else the nearest
    project's manifests."""
    if job["files"]:
        paths = [os.path.join(where, os.path.expanduser(f)) for f in job["files"]]
        skipped = [p for p in paths if not p.endswith((".txt", ".in"))]
        if skipped:
            log("SkipFile", f"not a *.txt/*.in requirements file: {skipped}")
        return [p for p in paths if p not in skipped]
    for d in up(where):
        found = files_in(d, SYNC_FILES[job["eco"]])
        if found:
            return found
    return []


def baseline(path, proj):
    """(names, texts) to diff path against: its HEAD version, else the lockfile; None to skip."""
    status, text = head_text(path) if proj.in_git else ("absent", "")
    if status == "tracked":
        return {key(proj.eco, n) for n in safe(manifest_names, path, text)}, []
    if status == "error":
        return None
    if proj.lock is None:
        log("NoLock", f"{path}: no HEAD version and no lockfile, names not looked up")
    return proj.lock


def sync_names(job, proj, where):
    """Names new in the manifests a sync-style install reads, in manifest order, capped."""
    new = []
    for path in sync_files(job, where):
        if time.monotonic() >= DEADLINE:
            log("Deadline", f"stopped reading manifests at {path}")
            break
        before = baseline(path, proj)
        if before is not None:
            new += [n for n in safe(manifest_names, path, safe(read, path, default=""))
                    if not is_declared(proj.eco, n, before)]
    new = [n for n in ordered(new) if re.fullmatch(VALID[proj.eco], n)
           and key(proj.eco, n) not in proj.internal]
    if len(new) > SYNC_CAP:
        log("Cap", f"{len(new) - SYNC_CAP} names not looked up: {new[SYNC_CAP:]}")
    return new[:SYNC_CAP]


def local_bin(name, where):
    return any(os.path.exists(os.path.join(d, "node_modules", ".bin", name.rsplit("/", 1)[-1]))
               for d in up(where, False))


def collect(command, cwd, env=None):
    """Return [(eco, name, explicit)] that need a registry lookup. explicit: a plain install or
    runner target, parsed with certainty (a 404 denies); otherwise a 404 asks."""
    env = os.environ if env is None else env
    found, projects = {}, {}
    for job in parse(command):
        eco, where = job["eco"], os.path.normpath(os.path.join(cwd, job["cd"]))
        if job["private"] or env_private(eco, {**env, **job["env"]}):
            continue
        if (eco, where) not in projects:
            projects[eco, where] = Project(eco, where)
        proj = projects[eco, where]
        explicit = [n for n in job["names"] if re.fullmatch(VALID[eco], n)]
        explicit = [n for n in explicit if not proj.known(n)
                    and not (job["npx"] and local_bin(n, where))]
        derived = sync_names(job, proj, where) if job["sync"] or job["files"] else []
        for n in ordered(explicit + derived):
            if not proj.private(n):
                deny_ok = n in explicit and not job["uncertain"]
                found[eco, n] = found.get((eco, n), False) or deny_ok
    return [(eco, n, x) for (eco, n), x in found.items()]


# ---------------------------------------------------------------- registry lookups

def http_get(url):
    """GET url -> (status, body), body None when it exceeds MAX_BODY."""
    import urllib.error, urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "dep-guard-hook (local)",
                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            body = r.read(MAX_BODY + 1)
            return r.status, None if len(body) > MAX_BODY else body
    except urllib.error.HTTPError as e:
        return e.code, b""


def first_published(eco, doc):
    from datetime import datetime
    if eco == "pypi":
        stamp = min((f["upload_time_iso_8601"] for fs in doc.get("releases", {}).values() for f in fs),
                    default=None)
    elif eco == "npm":
        stamp = doc.get("time", {}).get("created")
    else:
        stamp = doc["crate"]["created_at"]
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")) if stamp else None


def check(eco, name, explicit, fetch=http_get):
    """Return ('deny'|'ask', reason) or None. A 404 denies an explicit name and asks otherwise;
    any other non-200 logs and allows."""
    import urllib.parse
    from datetime import datetime, timezone
    label, url = REGISTRY[eco]
    url = url.format(urllib.parse.quote(name, safe="@"))
    status, body = fetch(url)
    if status == 404 and explicit:
        return "deny", f"{name} not found on the public {label} (likely a hallucinated package name)"
    if status == 404:
        return "ask", f"{name} not found on the public {label}; if this is an internal package, approve"
    if status != 200:
        log("HTTPStatus", f"{status} {url}")
        return None
    if body is None:
        return None  # body over MAX_BODY: only long-established packages are that large
    doc = json.loads(body)
    if eco == "npm":
        latest = doc.get("dist-tags", {}).get("latest")
        msg = doc.get("versions", {}).get(latest, {}).get("deprecated")
        if isinstance(msg, str) and msg:
            return "ask", f"{name} is deprecated on npm: {msg[:80]}"
    created = first_published(eco, doc)
    if created is None:
        return None
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    days = (datetime.now(timezone.utc) - created).days
    if days < MAX_AGE_DAYS:
        return "ask", f"{name} was first published {days} days ago on {label}: confirm it is the intended package"
    return None


def decide(items, check_fn, deadline):
    """Look up in parallel (crates.io at most 2 at a time); stop at the first deny or at the
    deadline (unfinished lookups allow)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor, as_completed
    crates_slots = threading.BoundedSemaphore(2)

    def one(eco, name, explicit):
        if eco != "crates":
            return check_fn(eco, name, explicit)
        with crates_slots:
            return check_fn(eco, name, explicit)

    results, pool = [], ThreadPoolExecutor(max_workers=8)
    futures = [pool.submit(one, *item) for item in items]
    try:
        for f in as_completed(futures, timeout=max(0.0, deadline - time.monotonic())):
            try:
                r = f.result()
            except Exception as e:
                log(type(e).__name__, e)
                continue
            if r:
                results.append(r)
                if r[0] == "deny":
                    break
    except TimeoutError:
        log("Deadline", f"{sum(not f.done() for f in futures)} lookups unfinished, allowed")
    pool.shutdown(wait=False, cancel_futures=True)
    return results


def decision(results):
    kinds = {k for k, _ in results}
    text = "; ".join(f"{k.upper()}: {t}" if len(kinds) > 1 else t for k, t in results)
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
            "permissionDecision": "deny" if "deny" in kinds else "ask",
            "permissionDecisionReason": text}}


def disabled():
    return (os.environ.get("DEP_GUARD") == "off"
            or os.path.exists(os.path.expanduser("~/.claude/hooks/dep-guard.off")))


def main():
    data = json.loads(sys.stdin.read())
    if not isinstance(data, dict) or data.get("tool_name") != "Bash":
        return
    cmd = (data.get("tool_input") or {}).get("command") or ""
    if not isinstance(cmd, str) or not any(t in cmd for t in TRIGGERS):
        return
    cwd = data.get("cwd")
    cwd = cwd if isinstance(cwd, str) and os.path.isdir(cwd) else os.getcwd()
    results = decide(collect(cmd, cwd), check, DEADLINE)
    if results:
        print(json.dumps(decision(results)))


if __name__ == "__main__":
    if disabled():
        os._exit(0)
    os.umask(0o077)
    if "--selftest" in sys.argv:
        import subprocess
        here = os.path.dirname(os.path.abspath(__file__))
        os._exit(subprocess.call([sys.executable, "-I", os.path.join(here, "dep_guard_test.py"),
                                  os.path.abspath(__file__)]))
    try:
        main()
    except Exception as e:  # fail open: a broken guard must never block every Bash call
        log(type(e).__name__, e)
    sys.stdout.flush()
    os._exit(0)  # do not wait for lookup threads still running past the deadline
