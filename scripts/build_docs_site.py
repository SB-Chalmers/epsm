# File: build_docs_site.py
# Purpose: Build the combined EPSM documentation site from every package's Sphinx reference.
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: MIT; see the project-root LICENSE.
# Date created: 2026-12-16
# Date modified: 2026-12-16
"""Build one documentation site for the tested EPSM package combination.

Each package keeps its own Sphinx project. This script checks out every package at
the revision named in a compatibility manifest, installs them together in one
environment, builds each reference with warnings as errors into its own folder
(``core/``, ``data/``, ...) and writes a landing page that lists the packages,
their versions and their guides.

Usage::

    python scripts/build_docs_site.py --out site
    python scripts/build_docs_site.py --manifest compatibility-candidate.json --out site
    python scripts/build_docs_site.py --clones ../ --out site   # local clones as they are

Needs Git, ``uv``, Node.js (for the Viewer's browser bundle) and a Rust toolchain
(for epsm_rc). The site is published by the manual "Documentation site" workflow.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GITHUB = "https://github.com/SB-Chalmers"
SPHINX = "sphinx>=7,<9"  # epsm_core and epsm_rc are not yet checked against Sphinx 9.


@dataclass(frozen=True)
class Package:
    """Where one package's reference lives and where it goes in the site."""

    name: str
    title: str
    path: str
    docs: str = "docs"
    extras: str = "docs"


# Listed in reading order for a researcher: the facade first, then the parts.
PACKAGES = (
    Package("epsm", "EPSM", "epsm"),
    Package("epsm_core", "EPSM Core", "core", docs="docs/reference"),
    Package("epsm_data", "EPSM Data", "data"),
    Package("epsm_rc", "EPSM RC", "rc"),
    Package("epsm_lca", "EPSM LCA", "lca"),
    Package("epsm_db", "EPSM Database", "db"),
    Package("epsm_workflows", "EPSM Workflows", "workflows"),
    Package("epsm_studies", "EPSM Studies", "studies"),
    # Its notebook pages need IPython's highlighter, as in smhi2epw's own docs job.
    Package("smhi2epw", "smhi2epw", "smhi2epw", extras="docs,tutorials"),
    Package("epsm_viewer", "EPSM Viewer", "viewer"),
)

# Parts of EPSM without a Python reference; the landing page links to them.
OTHER_PROJECTS = (
    ("EPSM Studio", "epsm_studio", "The web application for running studies."),
    (
        "Developer handbook",
        "epsm_development",
        "How EPSM packages are written and released.",
    ),
)


def run(*args: str | Path, cwd: Path | None = None) -> None:
    """Run a command and stop the build if it fails."""
    print("+", " ".join(str(a) for a in args), flush=True)
    subprocess.run([str(a) for a in args], cwd=cwd, check=True)


def git_output(source: Path, *args: str) -> str:
    """Return the output of a Git command in ``source``."""
    return subprocess.run(
        ["git", "-C", str(source), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def platform_name(manifest: dict) -> str:
    """Return the platform version name from the manifest, e.g. ``EPSM 2026.12``."""
    platform = manifest.get("platform")
    if isinstance(platform, dict):
        platform = platform.get("name")
    return str(platform or manifest.get("name") or "EPSM")


def checkout(package: Package, revision: str, sources: Path) -> Path:
    """Fetch one package at an exact revision into ``sources``."""
    if revision == "self":
        return ROOT
    target = sources / package.name
    if not target.exists():
        run("git", "init", "-q", target)
        run(
            "git",
            "-C",
            target,
            "remote",
            "add",
            "origin",
            f"{GITHUB}/{package.name}.git",
        )
    run("git", "-C", target, "fetch", "-q", "--depth", "1", "origin", revision)
    run("git", "-C", target, "checkout", "-q", "--force", "FETCH_HEAD")
    return target


def install(packages: dict[str, Path], venv: Path) -> Path:
    """Install every package with its ``docs`` extra in one fresh environment."""
    if "epsm_viewer" in packages:
        viewer = packages["epsm_viewer"]
        run("npm", "ci", "--no-audit", "--no-fund", cwd=viewer)
        run("npm", "run", "build", cwd=viewer)
    shutil.rmtree(venv, ignore_errors=True)
    run(
        "uv",
        "venv",
        "-q",
        "-p",
        f"{sys.version_info.major}.{sys.version_info.minor}",
        venv,
    )
    python = venv / "bin" / "python"
    specs = [SPHINX]
    for package in PACKAGES:
        if package.name in packages:
            specs += ["-e", f"{packages[package.name]}[{package.extras}]"]
    run("uv", "pip", "install", "-q", "--python", python, *specs)
    return python


def project_metadata(source: Path) -> dict:
    """Read ``[project]`` from a package's pyproject.toml."""
    with open(source / "pyproject.toml", "rb") as handle:
        return tomllib.load(handle).get("project", {})


def site_bar(depth: int, name: str, title: str, version: str) -> str:
    """Return the thin bar that links every reference page back to the landing page."""
    home = "../" * depth + "index.html"
    return (
        '<div style="font:14px/1.4 system-ui,sans-serif;background:#16324f;color:#fff;'
        'padding:6px 16px">'
        f'<a href="{home}" style="color:#fff;font-weight:600;text-decoration:none">'
        f"{html.escape(name)} documentation</a>"
        f" &middot; {html.escape(title)} {html.escape(version)}</div>"
    )


def add_site_bar(folder: Path, name: str, title: str, version: str) -> None:
    """Insert the site bar after the opening body tag of every built page."""
    for page in folder.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        start = text.find("<body")
        end = text.find(">", start) + 1 if start >= 0 else 0
        if not end:
            continue
        depth = len(page.relative_to(folder.parent).parts) - 1
        bar = site_bar(depth, name, title, version)
        page.write_text(text[:end] + bar + text[end:], encoding="utf-8")


def build_reference(python: Path, package: Package, source: Path, out: Path) -> None:
    """Build one package's Sphinx reference with warnings as errors."""
    target = out / package.path
    shutil.rmtree(target, ignore_errors=True)
    doctrees = out.parent / f".doctrees-{out.name}" / package.path
    run(
        python,
        "-m",
        "sphinx",
        "-b",
        "html",
        "-W",
        "--keep-going",
        "-q",
        "-d",
        doctrees,
        source / package.docs,
        target,
    )


def landing_page(name: str, rows: list[dict]) -> str:
    """Return the landing page that lists every package in the site."""
    items = []
    for row in rows:
        links = [f'<a href="{row["path"]}/index.html">API reference</a>']
        links.append(f'<a href="{row["guide"]}">{row["guide_label"]}</a>')
        links.append(f'<a href="{row["source"]}">Source</a>')
        items.append(
            "<tr>"
            f'<td><a href="{row["path"]}/index.html"><strong>{html.escape(row["title"])}</strong></a>'
            f"<br><code>{html.escape(row['name'])}</code></td>"
            f"<td>{html.escape(row['version'])}</td>"
            f"<td>{html.escape(row['description'])}</td>"
            f'<td class="links">{" &middot; ".join(links)}</td>'
            "</tr>"
        )
    others = "".join(
        f'<li><a href="{GITHUB}/{repo}">{html.escape(title)}</a>: {html.escape(text)}</li>'
        for title, repo, text in OTHER_PROJECTS
    )
    title = f"{name} documentation"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body {{ font: 16px/1.5 system-ui, sans-serif; margin: 0; color: #1d2733; }}
header {{ background: #16324f; color: #fff; padding: 32px 24px; }}
header h1 {{ margin: 0 0 8px; font-size: 28px; }}
header p {{ margin: 0; max-width: 46em; }}
header a, header code {{ color: #fff; }}
main {{ max-width: 1100px; margin: 0 auto; padding: 24px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ text-align: left; vertical-align: top; padding: 10px 8px;
  border-bottom: 1px solid #d8dee6; }}
th {{ font-size: 13px; text-transform: uppercase; color: #5b6875; }}
td.links {{ white-space: nowrap; }}
a {{ color: #1b5e9e; }}
code {{ font-size: 13px; color: #5b6875; }}
@media (max-width: 720px) {{
  thead {{ display: none; }}
  tr, td {{ display: block; border: 0; padding: 2px 0; }}
  tr {{ border-bottom: 1px solid #d8dee6; padding: 12px 0; }}
  td.links {{ white-space: normal; }}
}}
</style>
</head>
<body>
<header>
<h1>{html.escape(title)}</h1>
<p>Simulate the energy use, climate impact and cost of Swedish buildings and their
renovations. These packages were tested together as {html.escape(name)}. Start with
<a href="epsm/index.html">EPSM</a>: <code>from epsm import Building, Portfolio</code>.</p>
</header>
<main>
<table>
<thead><tr><th>Package</th><th>Version</th><th>What it does</th><th>Read</th></tr></thead>
<tbody>
{chr(10).join(items)}
</tbody>
</table>
<h2>Also part of EPSM</h2>
<ul>{others}</ul>
<p>Package versions come from
<a href="compatibility.json"><code>compatibility.json</code></a>.</p>
</main>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=ROOT / "compatibility.json")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "site")
    parser.add_argument("--work", type=Path, default=ROOT / ".docs-site")
    parser.add_argument(
        "--clones",
        type=Path,
        help="Folder with one clone per package; use them as they are instead of "
        "checking out the manifest revisions.",
    )
    parser.add_argument(
        "--name", help="Platform version name; default: the manifest's platform name."
    )
    parser.add_argument(
        "--no-install", action="store_true", help="Reuse the environment in --work."
    )
    args = parser.parse_args(argv)

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    pins = manifest["packages"]
    name = args.name or platform_name(manifest)
    work = args.work.resolve()
    out = args.out.resolve()
    work.mkdir(parents=True, exist_ok=True)
    os.environ["GIT_LFS_SKIP_SMUDGE"] = "1"  # The references need no LFS data.

    sources: dict[str, Path] = {}
    for package in PACKAGES:
        if args.clones:
            clone = (args.clones / package.name).resolve()
            sources[package.name] = (
                ROOT if package.name == "epsm" and not clone.exists() else clone
            )
        else:
            sources[package.name] = checkout(
                package, pins[package.name]["revision"], work / "src"
            )

    venv = work / "venv"
    python = venv / "bin" / "python" if args.no_install else install(sources, venv)

    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    rows, failed = [], []
    for package in PACKAGES:
        source = sources[package.name]
        meta = project_metadata(source)
        version = pins.get(package.name, {}).get("version") or meta.get("version", "")
        commit = git_output(source, "rev-parse", "HEAD")
        try:
            build_reference(python, package, source, out)
        except subprocess.CalledProcessError:
            failed.append(package.name)
            continue
        add_site_bar(out / package.path, name, package.title, version)
        guide = "docs/guide.md" if (source / "docs" / "guide.md").exists() else ""
        rows.append(
            {
                "name": package.name,
                "title": package.title,
                "path": package.path,
                "version": version,
                "commit": commit,
                "description": meta.get("description", ""),
                "guide": f"{GITHUB}/{package.name}/blob/{commit}/{guide or 'README.md'}",
                "guide_label": "Guide" if guide else "README",
                "source": f"{GITHUB}/{package.name}/tree/{commit}",
            }
        )
    if failed:
        print("Reference build failed for: " + ", ".join(failed), file=sys.stderr)
        return 1

    (out / "index.html").write_text(landing_page(name, rows), encoding="utf-8")
    shutil.copyfile(args.manifest, out / "compatibility.json")
    (out / "site.json").write_text(
        json.dumps({"platform": name, "packages": rows}, indent=2) + "\n",
        encoding="utf-8",
    )
    (out / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Built {name} documentation for {len(rows)} packages in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
