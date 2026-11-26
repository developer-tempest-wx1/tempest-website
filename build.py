#!/usr/bin/env python3
"""Builds the Tempest-NWP v2 website, wiki and read-only source browser.

Usage:  python build.py [--repo PATH] [--out dist]
Needs:  pip install markdown pygments
If --repo is missing, the upstream repository is cloned (shallow).
"""
import argparse, ast, html, json, os, re, shutil, subprocess, sys
from pathlib import Path
from string import Template
import markdown
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_for_filename, TextLexer
from pygments.util import ClassNotFound

REPO_URL = "https://github.com/developer-tempest-wx1/Tempest-NWPv2"
BLOB, TREE = REPO_URL + "/blob/main/", REPO_URL + "/tree/main/"
SITE_BASE = os.environ.get("SITE_BASE", "/")
HERE = Path(__file__).parent

ap = argparse.ArgumentParser()
ap.add_argument("--repo", default=str(HERE / "Tempest-NWPv2"))
ap.add_argument("--out", default=str(HERE / "dist"))
a = ap.parse_args()
SRC, OUT = Path(a.repo), Path(a.out)
if not SRC.exists():
    subprocess.check_call(["git", "clone", "--depth", "1", REPO_URL + ".git", str(SRC)])
try:
    COMMIT = subprocess.check_output(["git", "-C", str(SRC), "rev-parse", "--short", "HEAD"], text=True).strip()
except Exception:
    COMMIT = "unknown"
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
shutil.copytree(HERE / "assets", OUT / "assets")

CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "media-src 'self'; connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'")

def esc(s): return html.escape(s, quote=True)
def clean_html(h):
    h = re.sub(r"<script.*?</script>", "", h, flags=re.S | re.I)
    h = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", h, flags=re.I)
    return re.sub(r"\sstyle\s*=\s*(\"[^\"]*\"|'[^']*')", "", h, flags=re.I)  # inline styles are blocked by the CSP

# ---------------------------------------------------------------- source files
EXCL = {".git", "target", "__pycache__", "node_modules"}
files = []
for p in sorted(SRC.rglob("*")):
    if p.is_file() and not (set(p.relative_to(SRC).parts) & EXCL):
        files.append(p.relative_to(SRC).as_posix())
def read_text(rel):
    try:
        b = (SRC / rel).read_bytes()
        if len(b) > 400_000 or b"\0" in b: return None
        return b.decode("utf-8")
    except Exception:
        return None
TEXT = {f: read_text(f) for f in files}
RENDERED = {f for f, t in TEXT.items() if t is not None}

# ---------------------------------------------------------------- markdown
WIKI_MAP = {"docs/BENCHMARK_IMPROVEMENTS_STAP1_TO_6.md": "benchmarks", "docs/PHYSICS_SOURCES.md": "physics-sources",
            "docs/nemo_si3_v2_port_design.md": "nemo-si3", "REPORT.md": "report", "README.md": "overview"}
def fix_links(h, rel_root):
    def sub(m):
        u = m.group(1)
        if re.match(r"^(https?:|mailto:|#)", u):
            return m.group(0) if u.startswith(("#", "mailto:")) else f'href="{u}" rel="noopener noreferrer"'
        path, _, frag = u.partition("#")
        path = path.lstrip("./")
        if path in WIKI_MAP: return f'href="{rel_root}wiki/{WIKI_MAP[path]}.html{"#" + frag if frag else ""}"'
        if path in RENDERED: return f'href="{rel_root}code/{path}.html{"#" + frag if frag else ""}"'
        return f'href="{(TREE if path.endswith("/") or "." not in path.split("/")[-1] else BLOB)}{path}" rel="noopener noreferrer"'
    return re.sub(r'href="([^"]+)"', sub, h)

def md_render(text, rel_root):
    md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists", "codehilite", "attr_list"],
                           extension_configs={"codehilite": {"css_class": "hl", "guess_lang": False},
                                              "toc": {"toc_depth": "2-3", "permalink": False}})
    h = clean_html(md.convert(text))
    h = h.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    return fix_links(h, rel_root), md.toc_tokens

def toc_links(tokens):
    out = []
    for t in tokens:
        out.append(f'<a href="#{t["id"]}">{t["name"]}</a>')
        for c in t.get("children", []):
            out.append(f'<a class="l3" href="#{c["id"]}">{c["name"]}</a>')
    return "\n".join(out)

def first_line(doc):
    for ln in (doc or "").strip().splitlines():
        if ln.strip(): return ln.strip()
    return ""

# ---------------------------------------------------------------- page shell
SEARCH = []
def shell(title, body, root, active="", desc="", lang="en"):
    nav = "".join(f'<a class="t" href="{root}{h}"{" aria-current=page" if k == active else ""}>{n}</a>'
                  for k, n, h in [("home", "Home", "index.html"), ("wiki", "Wiki", "wiki/overview.html"),
                                  ("code", "Code", "code/index.html"), ("sec", "Security", "security.html")])
    return Template("""<!doctype html>
<html lang="$lang"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="$csp">
<meta name="referrer" content="no-referrer"><meta name="color-scheme" content="dark">
<title>$title</title><meta name="description" content="$desc">
<link rel="icon" href="$root/assets/mark.png" type="image/png"><link rel="apple-touch-icon" href="$root/assets/apple-touch-icon.png">
<link rel="stylesheet" href="$root/assets/app.css"></head>
<body data-root="$rootdata"><a class="skip" href="#main">Skip to content</a>
<nav class="top" aria-label="Main"><div class="in"><a class="brand" href="$root/index.html"><img src="$root/assets/mark.png" alt="" width="34" height="34"><span>Tempest-NWP v2</span></a>
$nav<div class="sbox"><input id="q" type="search" placeholder="Search  ( / )" aria-label="Search the wiki and code" autocomplete="off"><div class="sres" id="qres" hidden></div></div>
<button class="ib" id="theme" aria-label="Switch light or dark theme" title="Switch theme">◐</button></div></nav>
<main id="main">$body</main>
<footer><div class="w"><div><b>Tempest-NWP v2</b><br>Apache License 2.0 · built from commit <code>$commit</code></div>
<nav aria-label="Footer"><a href="$repo" rel="noopener noreferrer">GitHub</a><a href="$root/security.html">Security</a><a href="$root/security.html#privacy">Privacy</a><button id="cs">Privacy settings</button></nav></div></footer>
<div class="cb" id="cb" role="dialog" aria-labelledby="cbt" hidden><h3 id="cbt">Your privacy choice</h3>
<p>This site stores nothing by default and has no tracking or advertising. You can allow one optional setting: remembering your light or dark theme on this device.</p>
<div class="a"><button class="btn" id="cn">Essential only</button><button class="btn" id="cy">Allow optional</button></div></div>
<script src="$root/assets/search-index.js"></script><script src="$root/assets/app.js"></script></body></html>""").substitute(
        lang=lang, csp=CSP, title=esc(title) + " · Tempest-NWP v2" if title != "Tempest-NWP v2" else title,
        desc=esc(desc), rootdata=root, root=root.rstrip("/") if root else ".", nav=nav, body=body, commit=COMMIT, repo=REPO_URL)

def write(rel, content):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")

def depth_root(rel):
    d = rel.count("/")
    return "../" * d if d else ""

# ---------------------------------------------------------------- wiki content
readme = (SRC / "README.md").read_text(encoding="utf-8")
secs, cur, intro = {}, None, []
for ln in readme.splitlines():
    if ln.startswith("## "): cur = ln[3:].strip(); secs[cur] = []
    elif cur is None: intro.append(ln)
    else: secs[cur].append(ln)
def sec(name): return "\n".join(secs.get(name, [])).strip().rstrip("-").strip()
def find(prefix):
    for k in secs:
        if k.startswith(prefix): return k
    return prefix

pages = {}  # slug -> (title, markdown or html, kind)
pages["overview"] = ("Overview", "\n".join(intro[1:]).strip() + "\n\n## Key architecture highlights\n\n" + sec("Key Architecture Highlights"), "md")
pages["domains"] = ("Domains and grids", sec("Supported Domains"), "md")
pages["install"] = ("Install and build", sec(find("Prerequisites")), "md")
pages["static-data"] = ("Static geophysical data", sec(find("Static Geophysical")), "md")
pages["running"] = ("Running forecasts and benchmarks", sec(find("Running Forecasts")), "md")
pages["layout"] = ("Repository layout and license", "## Repository layout\n\n" + sec("Repository Layout") + "\n\n## License and data attribution\n\n" + sec(find("License")), "md")
for slug, rel, title in [("physics-sources", "docs/PHYSICS_SOURCES.md", "Physics sources"),
                         ("benchmarks", "docs/BENCHMARK_IMPROVEMENTS_STAP1_TO_6.md", "Benchmark improvements, steps 1 to 6"),
                         ("nemo-si3", "docs/nemo_si3_v2_port_design.md", "NEMO and SI3 port design"),
                         ("report", "REPORT.md", "Research and verification report (Dutch)")]:
    t = (SRC / rel).read_text(encoding="utf-8")
    t = re.sub(r"\A#\s+.*\n", "", t.lstrip())  # drop the document's own H1; the page title replaces it
    pages[slug] = (title, t, "md")

# ---- generated reference: Python modules
def sig(fn):
    try: return f"{fn.name}({ast.unparse(fn.args)})"
    except Exception: return fn.name + "(...)"
GROUPS = [("Ingest and observations", lambda p: "ingest_" in p or "download_all" in p or "titan_qc" in p),
          ("Data assimilation", lambda p: "/da/" in p),
          ("Static fields and surface", lambda p: any(k in p for k in ["static_fields", "land_static", "copernicus_dem", "bathymetry", "hwsd22", "soil_model", "flake_model"])),
          ("Setup, nesting and running", lambda p: any(k in p for k in ["runner", "daemon", "ic_builder", "lbc_manager", "ecmwf_lbc", "vertical_interp", "projection"])),
          ("Verification and products", lambda p: any(k in p for k in ["verification", "knmi_verify", "diagnostics", "export_products", "restart_validator", "ensemble", "notifier"])),
          ("Bridges", lambda p: "bridge" in p or "adapter" in p)]
pyfiles = [f for f in files if f.startswith("python/") and f.endswith(".py") and TEXT.get(f)]
grouped = {g: [] for g, _ in GROUPS}; grouped["Other"] = []
for f in pyfiles:
    for g, test in GROUPS:
        if test(f): grouped[g].append(f); break
    else: grouped["Other"].append(f)
def py_info(f):
    try: t = ast.parse(TEXT[f])
    except SyntaxError: return "", [], []
    doc = ast.get_docstring(t) or ""
    cls = [(n.name, first_line(ast.get_docstring(n))) for n in t.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]
    fns = [(sig(n), first_line(ast.get_docstring(n))) for n in t.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_")]
    return doc, cls, fns
GTOC = []
body = ["The Python package `tempest_v2` and its modules, generated from the source docstrings at build time. Every module links to its full source.\n"]
for g, fl in grouped.items():
    if not fl: continue
    GTOC.append({"id": re.sub(r"\W+", "-", g.lower()), "name": g, "children": []})
    body.append(f'\n<h2 id="{GTOC[-1]["id"]}">{g}</h2>\n')
    for f in fl:
        if f.endswith("__init__.py") and not py_info(f)[0]: continue
        doc, cls, fns = py_info(f)
        mid = re.sub(r"\W+", "-", f[:-3]).strip("-")
        inner = md_render(doc, "../")[0] if doc else ""
        if cls: inner += "<h4>Classes</h4><ul>" + "".join(f"<li><code>{esc(n)}</code> {esc(d)}</li>" for n, d in cls) + "</ul>"
        if fns: inner += "<h4>Functions</h4><ul>" + "".join(f"<li><code>{esc(n)}</code> {esc(d)}</li>" for n, d in fns[:40]) + "</ul>"
        inner += f'<p><a href="../code/{f}.html">View source</a></p>'
        body.append(f'\n<details class="mod" id="{mid}"><summary><b>{esc(f)}</b><span>{esc(first_line(doc))[:110]}</span></summary><div class="bd">{inner}</div></details>\n')
pages["python-api"] = ("Python modules", "\n".join(body), "html")

# ---- generated reference: scripts
def argparse_rows(t):
    rows = []
    try: tree = ast.parse(t)
    except SyntaxError: return rows
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_argument":
            flags = [x.value for x in n.args if isinstance(x, ast.Constant) and isinstance(x.value, str)]
            kw = {k.arg: k.value for k in n.keywords}
            def lit(v):
                try: return str(ast.literal_eval(v))
                except Exception: return ast.unparse(v) if v is not None else ""
            rows.append((", ".join(flags), lit(kw.get("default")) if "default" in kw else "", lit(kw.get("help")) if "help" in kw else ""))
    return rows
body = ["Command-line entry points in `scripts/`. Flags are read from each script’s `argparse` definitions at build time.\n"]
for f in [x for x in files if x.startswith("scripts/") and TEXT.get(x)]:
    t = TEXT[f]
    body.append(f"\n## `{f.split('/')[-1]}`\n")
    if f.endswith(".py"):
        d = ast.get_docstring(ast.parse(t)) if t.strip() else ""
        if d: body.append(d.strip() + "\n")
        rows = argparse_rows(t)
        if rows:
            body.append("| Flag | Default | Description |\n| :--- | :--- | :--- |")
            for fl, df, hp in rows: body.append(f"| `{fl}` | {('`' + df + '`') if df else ''} | {hp.replace('|', '/').replace(chr(10), ' ')} |")
    else:
        head = [ln[1:].strip() for ln in t.splitlines()[:30] if ln.startswith("#") and not ln.startswith("#!")]
        if head: body.append("\n".join(head)[:1500] + "\n")
    body.append(f"\n[View source](code/{f}.html)\n")
pages["scripts"] = ("Scripts and command-line flags", "\n".join(body).replace("](code/", "](../code/"), "md")

# ---- generated reference: Rust and CUDA
body = ["Public items of the Rust crates and the CUDA kernels, extracted from the source at build time.\n"]
for f in [x for x in files if x.startswith("crates/") and x.endswith(".rs") and TEXT.get(x)]:
    t = TEXT[f]
    docs = " ".join(ln.strip()[3:].strip() for ln in t.splitlines() if ln.strip().startswith("//!"))
    items = re.findall(r"^\s*pub\s+(?:unsafe\s+)?(?:extern\s+\"C\"\s+)?(fn|struct|enum|const|static|trait|mod|type)\s+(\w+)", t, flags=re.M)
    body.append(f"\n## `{f}`\n")
    if docs: body.append(docs[:600] + "\n")
    if items: body.append(", ".join(f"`{k} {n}`" for k, n in items[:60]) + "\n")
    body.append(f"\n[View source](code/{f}.html)\n")
kern = [(x, re.findall(r"__global__\s+(?:void|static\s+void)\s+(\w+)", TEXT[x])) for x in files if re.search(r"\.(cu|cuh|h)$", x) and TEXT.get(x)]
if kern:
    body.append("\n## CUDA sources\n\n| File | Kernels |\n| :--- | :--- |")
    for x, ks in kern: body.append(f"| [`{x}`](code/{x}.html) | {', '.join('`' + k + '`' for k in ks[:30]) or 'declarations'} |")
pages["rust-cuda"] = ("Rust crates and CUDA kernels", "\n".join(body).replace("](code/", "](../code/"), "md")

ORDER = [("Getting started", ["overview", "install", "static-data", "running"]),
         ("Model", ["domains", "physics-sources", "benchmarks", "nemo-si3"]),
         ("Reference", ["python-api", "scripts", "rust-cuda", "layout"]),
         ("Research", ["report"])]
FLAT = [s for _, l in ORDER for s in l]

def sidebar(cur):
    out = []
    for g, lst in ORDER:
        out.append(f"<h4>{g}</h4>")
        for s in lst:
            out.append(f'<a href="{s}.html"{" aria-current=page" if s == cur else ""}>{esc(pages[s][0])}</a>')
    return "".join(out)

def plain(h): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(h))).strip()
for slug in FLAT:
    title, content, kind = pages[slug]
    if kind == "md": h, toks = md_render(content, "../")
    else:
        intro_html = clean_html(markdown.markdown(content.split("\n", 1)[0]))
        h = intro_html + content.split("\n", 1)[1]; toks = GTOC
    i = FLAT.index(slug)
    pn = '<div class="pn">' + (f'<a href="{FLAT[i-1]}.html"><span>Previous</span>{esc(pages[FLAT[i-1]][0])}</a>' if i else "<span></span>") + \
         (f'<a href="{FLAT[i+1]}.html"><span>Next</span>{esc(pages[FLAT[i+1]][0])}</a>' if i < len(FLAT) - 1 else "") + "</div>"
    lang = "nl" if slug == "report" else "en"
    note = '<p class="note">This report is written in Dutch.</p>' if slug == "report" else ""
    ed = f'<p class="crumb"><a href="{REPO_URL}/commits/main" rel="noopener noreferrer">History on GitHub</a></p>' if slug != "python-api" else ""
    gen = '<p class="note">Generated from the source code at build time.</p>' if slug in ("python-api", "scripts", "rust-cuda") else ""
    body = (f'<div class="w wiki"><aside class="side" aria-label="Wiki">{sidebar(slug)}</aside><article lang="{lang}">'
            f'<p class="crumb"><a href="overview.html">Wiki</a> / {esc(title)}</p><h1>{esc(title)}</h1>{note}{gen}{h}{pn}</article>'
            f'<aside class="otp" aria-label="On this page"><h4>On this page</h4>{toc_links(toks)}</aside></div>')
    write(f"wiki/{slug}.html", shell(title, body, "../", "wiki", f"{title}: Tempest-NWP v2 documentation.", "en"))
    SEARCH.append({"t": title, "u": f"wiki/{slug}.html", "s": plain(h)[:140], "h": " ".join(t["name"].lower() for t in toks),
                   "b": plain(h).lower()[:12000]})

# ---------------------------------------------------------------- source browser
fmt = HtmlFormatter(linenos="table", cssclass="hl", anchorlinenos=True, lineanchors="L")
def loc(f): return (TEXT[f] or "").count("\n") + 1
for f in sorted(RENDERED):
    t = TEXT[f]
    try: lex = get_lexer_for_filename(f, t)
    except ClassNotFound: lex = TextLexer()
    code = highlight(t, lex, fmt)
    root = depth_root(f"code/{f}.html")
    crumbs = " / ".join(esc(x) for x in f.split("/"))
    body = (f'<div class="w pg"><p class="crumb"><a href="{root}code/index.html">Code</a> / {crumbs}</p>'
            f'<h1 class="fn">{esc(f.split("/")[-1])}</h1><p class="crumb">{loc(f)} lines · <a href="{BLOB}{esc(f)}" rel="noopener noreferrer">Open on GitHub</a> · '
            f'<a href="https://raw.githubusercontent.com/developer-tempest-wx1/Tempest-NWPv2/main/{esc(f)}" rel="noopener noreferrer">Raw</a></p>'
            f'<div class="src">{code}</div></div>')
    write(f"code/{f}.html", shell(f, body, root, "code", f"Source of {f} in Tempest-NWP v2."))
    if f.endswith((".py", ".rs", ".cu", ".md")):
        try: d = first_line(ast.get_docstring(ast.parse(t))) if f.endswith(".py") else ""
        except SyntaxError: d = ""
        SEARCH.append({"t": f, "u": f"code/{f}.html", "s": d or "Source file", "h": "", "b": (d or "").lower()})

def lang_of(f):
    return {"py": "Python", "rs": "Rust", "cu": "CUDA", "cuh": "CUDA", "h": "CUDA", "md": "Docs"}.get(f.rsplit(".", 1)[-1], None)
tot = {}
for f in RENDERED:
    l = lang_of(f)
    if l: tot[l] = tot.get(l, 0) + loc(f)
stats = "".join(f"<div><b>{v:,}</b><span>lines of {k}</span></div>" for k, v in sorted(tot.items(), key=lambda x: -x[1])[:4])
tree = {}
for f in files: tree.setdefault(f.split("/")[0] if "/" in f else ".", []).append(f)
tb = []
for d in sorted(tree, key=lambda x: (x != ".", x)):
    items = "".join(f'<li><a href="{f}.html">{esc(f)}</a><span>{loc(f) if f in RENDERED else "binary or large"}{" lines" if f in RENDERED else ""}</span></li>'
                    if f in RENDERED else f'<li><a href="{BLOB}{esc(f)}" rel="noopener noreferrer">{esc(f)}</a><span>on GitHub</span></li>' for f in tree[d])
    name = "Top-level files" if d == "." else d + "/"
    tb.append(f'<details{" open" if d in (".",) else ""}><summary>{esc(name)} <span>({len(tree[d])})</span></summary><ul>{items}</ul></details>')
cmd = f"git clone {REPO_URL}.git"
body = (f'<div class="w pg"><div class="crumb">Code</div><h1>Source code</h1><p class="lead2">Read every file here, with syntax highlighting and line links. This is a read-only mirror of the main branch at commit <code>{COMMIT}</code>.</p>'
        f'<div class="cmd"><code>{esc(cmd)}</code><button class="btn p" data-copy="{esc(cmd)}">Copy</button><a class="btn" href="{REPO_URL}" rel="noopener noreferrer">Open on GitHub</a></div>'
        f'<div class="stats">{stats}</div><div class="tree">{"".join(tb)}</div></div>')
write("code/index.html", shell("Source code", body, "../", "code", "Browse the Tempest-NWP v2 source code."))
SEARCH.append({"t": "Source code", "u": "code/index.html", "s": "Browse every file of the repository", "h": "", "b": "source code browse files rust cuda python"})

# ---------------------------------------------------------------- home
def bars():
    rows = [("step_full", "60 steps", 225.46, 204.73, "+10.1%"), ("step_rk3", "60 steps", 210.89, 191.28, "+10.3%"), ("step_phys", "20 calls", 47.05, 44.01, "+6.9%")]
    s = ['<svg viewBox="0 0 560 300" role="img" aria-label="Time per step before and after FP64/FP32 mixed precision, in milliseconds. step_full 225.46 to 204.73, step_rk3 210.89 to 191.28, step_phys 47.05 to 44.01.">']
    for i, (n, sub, b, a_, g) in enumerate(rows):
        y = 10 + i * 96; k = 380 / 230
        s.append(f'<text class="lbl" x="0" y="{y+14}">{n}</text><text class="lbl2" x="0" y="{y+30}">{sub} · {g}</text>')
        s.append(f'<rect class="bar-a" x="110" y="{y}" width="{b*k:.0f}" height="26" rx="5"/><text class="lbl2" x="{116+b*k:.0f}" y="{y+17}">{b} ms</text>')
        s.append(f'<rect class="bar-b" x="110" y="{y+34}" width="{a_*k:.0f}" height="26" rx="5"/><text class="lbl2" x="{116+a_*k:.0f}" y="{y+51}">{a_} ms</text>')
    s.append('<rect class="bar-a" x="110" y="292" width="10" height="8"/><text class="lbl2" x="126" y="300">before</text><rect class="bar-b" x="190" y="292" width="10" height="8"/><text class="lbl2" x="206" y="300">after</text></svg>')
    return "".join(s)
globe = ('<svg viewBox="0 0 400 220" aria-hidden="true"><ellipse class="st" cx="130" cy="110" rx="110" ry="62"/><ellipse class="st" cx="130" cy="110" rx="82" ry="44"/>'
         '<ellipse class="st" cx="130" cy="110" rx="52" ry="26"/><ellipse class="st" cx="270" cy="110" rx="112" ry="64"/><ellipse class="st" cx="270" cy="110" rx="76" ry="40"/>'
         '<ellipse class="st" cx="270" cy="110" rx="40" ry="20"/><path class="st2" d="M200 8 V212"/><circle class="em" cx="300" cy="82" r="6"/></svg>')
dom = [("d1_global_0p25", "Global lat-lon", "721 × 1440", "0.25° (~27.8 km)", "60 s"), ("d2_eu_lcc", "Europe LCC", "400 × 520", "7.5 km", "20 s"),
       ("d3_benelux_de_2p5km", "Benelux / DE LCC", "432 × 432", "2.5 km", "6 s"), ("d3_benelux_de_1p5km", "Benelux / DE LCC", "720 × 720", "1.5 km", "4 s")]
home = f"""<div class="w"><header class="hero"><div><span class="pill">Deterministic · Classical · GPU-accelerated</span>
<h1>Weather prediction from first principles</h1>
<p class="lead">Tempest-NWP v2 solves the compressible non-hydrostatic Euler equations in Rust and CUDA. No neural networks, no ML surrogates: every equation is classical atmospheric physics in SI units.</p>
<div class="btns"><a class="btn p" href="wiki/overview.html">Read the wiki</a><a class="btn" href="code/index.html">Browse the code</a></div></div>
<div class="vid"><video autoplay muted loop playsinline preload="auto" poster="assets/poster.jpg" aria-label="The Tempest globe assembling from grid points into flowing streamlines"><source src="assets/hero.mp4" type="video/mp4"></video></div></header>
<div class="facts"><div><b>0%</b><span>AI or machine learning</span></div><div><b>1.5 km</b><span>finest nested grid</span></div><div><b>+10.1%</b><span>step throughput with FP64/FP32 mix</span></div><div><b>.wx1</b><span>lossless WX-1 containers</span></div></div>
<section class="s"><div class="sh"><h2>What’s inside</h2><p>Each part links to its wiki page.</p></div><div class="bento">
<a class="b1" href="wiki/overview.html"><div>{globe}</div><div><h3>Non-hydrostatic GPU dynamical core</h3><p>Split-explicit RK3 with acoustic substepping, WENO-5 tracer advection and a terrain-following Klemp coordinate on an Arakawa C-grid.</p></div></a>
<a class="b2" href="wiki/benchmarks.html"><div><h3>Calibrated physics</h3><p>Radiation, fog, gust and microphysics fixes checked against KNMI stations and ERA5.</p></div><span class="more">Benchmarks</span></a>
<a class="b3" href="wiki/running.html"><div><h3>Data assimilation</h3><p>3D-Var with incremental analysis update.</p></div><span class="more">Run a forecast</span></a>
<a class="b4" href="wiki/static-data.html"><div><h3>High-resolution static data</h3><p>Copernicus DEM, GEBCO, ESA WorldCover, SoilGrids and FAO HWSD feed terrain, coast, land cover and soil.</p></div><span class="more">Static data</span></a>
<a class="b5" href="wiki/domains.html"><div><h3>Nested domains</h3><p>From global 0.25° down to 1.5 km over the Benelux and Germany.</p></div><span class="more">All domains</span></a>
<a class="b6" href="code/index.html"><div><h3>Read the source here</h3><p>Every file of the repository, highlighted and linkable, plus a wiki generated from its docstrings.</p></div><span class="more">Open the code browser</span></a></div></section>
<section class="s"><div class="sh"><h2>From observations to a forecast</h2><p>One deterministic chain, the same result every run.</p></div>
<ol class="steps"><li><b>Ingest</b><span>Static fields from open datasets and observations from KNMI, radiosondes and satellites.</span></li><li><b>Assimilate</b><span>3D-Var with IAU blends observations into the first guess.</span></li><li><b>Integrate</b><span>RK3 time stepping with acoustic substepping on the GPU.</span></li><li><b>Store</b><span>Restarts and outputs land in WX-1 containers.</span></li></ol></section>
<section class="s"><div class="bench"><div><h2>Faster with mixed precision</h2><p class="lead2">Prognostic state stays in FP64. Moving other fields to FP32 cut the time per step by about a tenth on an RTX 3060 (65 × 216 × 216, 800 m mountain).</p><p class="big">+10.3<i>%</i></p><p class="lead2">step_rk3 throughput, with max|w_dyn| and max|pip_dyn| both exactly 0.0.</p><a href="wiki/benchmarks.html">Read the benchmark notes</a></div><div>{bars()}</div></div></section>
<section class="s"><div class="sh"><h2>Supported domains</h2><a href="wiki/domains.html">See all nine</a></div><div class="scroll"><table><thead><tr><th>Domain</th><th>Grid</th><th>Size (ny × nx)</th><th>Spacing</th><th>dt</th></tr></thead><tbody>{"".join(f"<tr><td><code>{a_}</code></td><td>{b}</td><td>{c}</td><td>{d}</td><td>{e}</td></tr>" for a_, b, c, d, e in dom)}</tbody></table></div></section>
<section class="s"><div class="cols"><div><h2>Get the code</h2><p class="lead2">Apache 2.0. Needs Rust 1.85 or newer, CUDA 12 or newer and Python 3.10 or newer.</p></div><div><div class="cmd"><code>{esc(cmd)}</code><button class="btn p" data-copy="{esc(cmd)}">Copy</button></div><p class="lead2">Then run <code>./scripts/build.sh --arch auto</code>. <a href="wiki/install.html">Full build guide</a></p></div></div></section>
<section class="s"><div class="sec"><div><h2>Built to be hosted safely</h2><p class="lead2">A pre-built static site: no server code to attack, no database, no third-party requests.</p><a href="security.html">How it is secured</a></div>
<ul><li>Strict Content-Security-Policy, no third-party scripts</li><li>Self-hosted fonts, nothing loaded from other sites</li><li>Read-only code mirror served as static files</li><li>No cookies and no tracking</li></ul></div></section></div>"""
home = home.replace('class="lead2"', 'class="lead2"')
write("index.html", shell("Tempest-NWP v2", home, "", "home", "A classical, deterministic, GPU-accelerated non-hydrostatic numerical weather prediction model."))
SEARCH.append({"t": "Home", "u": "index.html", "s": "Weather prediction from first principles", "h": "", "b": "tempest nwp home deterministic gpu"})

# ---------------------------------------------------------------- security, 404, meta files
sec_body = """<div class="w pg"><div class="crumb">Security and privacy</div><h1>Security and privacy</h1>
<p class="lead2">This site is generated ahead of time and served as plain files.</p>
<h2>How the site is protected</h2><ul>
<li><b>Static files only.</b> No server code, no database and no login, so there is nothing to break into on the server.</li>
<li><b>Strict Content-Security-Policy.</b> Scripts, styles, images, fonts and media may only load from this site. Inline scripts and inline styles are blocked.</li>
<li><b>No third-party requests.</b> Fonts are hosted here. Your browser contacts only this site.</li>
<li><b>Security headers.</b> HTTPS only with HSTS, no MIME sniffing, no framing, no referrer, and a locked-down permissions policy.</li>
<li><b>Read-only code mirror.</b> Source pages are generated HTML. Changes are made on GitHub and the site is rebuilt from the main branch.</li>
<li><b>Traceable builds.</b> The footer shows the commit this build came from.</li></ul>
<h2 id="privacy">Privacy</h2><p>The site sets no cookies and has no analytics or advertising. If you choose “Allow optional”, your browser keeps one value, your light or dark theme, in local storage on your device. Choose “Essential only” or use “Privacy settings” in the footer to change your mind, which removes it.</p>
<p>The hosting provider may keep ordinary server logs, such as IP addresses, for operating the service. Their policy applies to those logs.</p>
<h2>Report a vulnerability</h2><p>Please use <a href="https://github.com/developer-tempest-wx1/Tempest-NWPv2/security/advisories/new" rel="noopener noreferrer">GitHub’s private security advisory form</a> instead of a public issue.</p></div>"""
write("security.html", shell("Security and privacy", sec_body, "", "sec", "How the Tempest-NWP v2 site is secured and what it stores."))
SEARCH.append({"t": "Security and privacy", "u": "security.html", "s": "Static site, strict CSP, no cookies", "h": "privacy", "b": "security privacy cookies csp headers"})
b404 = '<div class="w e404"><h1>Page not found</h1><p>That page does not exist, or it moved. Try the wiki or the search box.</p><a class="btn p" href="%swiki/overview.html">Open the wiki</a></div>' % SITE_BASE
t404 = shell("Page not found", b404, "", "")
t404 = t404.replace('href="./', 'href="' + SITE_BASE).replace('src="./', 'src="' + SITE_BASE).replace('href="index.html', 'href="' + SITE_BASE + 'index.html')
t404 = re.sub(r'href="((?:wiki|code)/[^"]*|security\.html[^"]*)"', lambda m: 'href="' + SITE_BASE + m.group(1) + '"', t404)
t404 = t404.replace('data-root=""', f'data-root="{SITE_BASE}"')
write("404.html", t404)
write("robots.txt", "User-agent: *\nAllow: /\n")
write(".well-known/security.txt", "Contact: https://github.com/developer-tempest-wx1/Tempest-NWPv2/security/advisories/new\nExpires: 2027-11-26T00:00:00Z\nPreferred-Languages: en, nl\n")
write("_headers", f"""/*
  Content-Security-Policy: {CSP}; frame-ancestors 'none'
  Strict-Transport-Security: max-age=31536000; includeSubDomains
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()
  Cross-Origin-Opener-Policy: same-origin
  Cross-Origin-Resource-Policy: same-origin
/assets/*
  Cache-Control: public, max-age=31536000, immutable
""")
(OUT / "assets" / "search-index.js").write_text("window.TEMPEST_IDX=" + json.dumps(SEARCH, ensure_ascii=False, separators=(",", ":")) + ";", encoding="utf-8")
print(f"built {sum(1 for _ in OUT.rglob('*.html'))} pages, search entries {len(SEARCH)}, commit {COMMIT}")
