"""Rules of the wiki content that a machine can check. Standard library only: it runs in public CI.

    tools/check_content.py [--base REF]

Errors (exit 1) cover the whole tree. With --base, the lines a change adds are also checked for words that break the
in-world voice (error) and for the prose tics of generated Polish (warning: rewrite or be able to defend each one).
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
SESSIONS, PEOPLE, NPCS = "01-Sessions", "02-People", "02-People/NPCs"
PARTY = "02-People/Bohaterowie"
ENTITY_DIRS = (PEOPLE, "03-Locations", "04-Items-and-Loot", "05-Lore")
FOLDER_LIST_PAGES = {"Katalog postaci"}

WIKILINK = re.compile(r"(?<!!)\[\[([^\]\n]+)\]\]")
IMAGE = re.compile(r"!\[[^\]\n]*\]\(\s*(<[^>\n]+>|[^)\s]+)[^)\n]*\)")
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---(?:\n|\Z)", re.DOTALL)
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)
SESSION_NAME = re.compile(r"Sesja (\d+) - \S.*")
ARC = re.compile(r"^### .+\(Sesj[ae] (\d+)(?:\s*[-–]\s*(\d+))?\)\s*$", re.MULTILINE)
LISTED = re.compile(
    r"^(?:\s*- |### )\[\[([^|\]\n]+)(?:\|([^\]\n]+))?\]\]", re.MULTILINE
)
ASSET_FIELD = re.compile(r"transcript|chat_log|video_script")
FORBIDDEN_FILE = re.compile(
    r"(?i)(^|/)(\.env(\..*)?|package(-lock)?\.json|id_(rsa|ed25519).*)$"
    r"|\.(pdf|flac|wav|ogg|opus|pcm|m4a|db|sqlite3?|pem|key)$"
)
PUBLISHED_PDFS = {
    "content/06-Rules/The Forge/ARK.pdf",
    "content/06-Rules/The Forge/HHH.pdf",
}

OUT_OF_WORLD = re.compile(r"\b(kampani\w*|[Ss]esj[aeięąo]\w*|gracz\w*|MG)\b")
TICS = re.compile(
    r"(?i)\b(potężn\w*|pradawn\w*|prastar\w*|mroczn\w*|niczym|jakby|jak ktoś, kto|nie tylko|lecz raczej|co więcej"
    r"|warto zauważyć|punkt\w* zwrotn\w*|za pomocą|to nie)\b|[–—]"
)


@dataclass
class Page:
    path: Path
    text: str
    meta: dict[str, str | list[str]]
    body: str

    @property
    def stem(self) -> str:
        return self.path.stem

    @property
    def draft(self) -> bool:
        return self.meta.get("draft") == "true"

    @property
    def title(self) -> str:
        return str(self.meta.get("title") or self.stem)

    def values(self, key: str) -> list[str]:
        value = self.meta.get(key, [])
        return [value] if isinstance(value, str) and value else list(value)


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def parse_meta(block: str) -> dict[str, str | list[str]]:
    """Top-level scalars and flat lists, the only shapes the notes use."""
    meta: dict[str, str | list[str]] = {}
    key = ""
    for line in block.splitlines():
        if m := re.match(r"([\w-]+):\s*(.*)$", line):
            key, raw = m.group(1), m.group(2).strip()
            if raw.startswith("[") and raw.endswith("]"):
                meta[key] = [
                    v.strip().strip("\"'") for v in raw[1:-1].split(",") if v.strip()
                ]
            else:
                meta[key] = raw.strip("\"'")
        elif key and (m := re.match(r"\s*- (.+)$", line)):
            old = meta[key]
            meta[key] = [
                *(old if isinstance(old, list) else []),
                m.group(1).strip().strip("\"'"),
            ]
    return meta


def read_page(path: Path) -> Page:
    text = path.read_text(encoding="utf-8-sig")
    fm = FRONTMATTER.match(text)
    return Page(
        path,
        text,
        parse_meta(fm.group(1)) if fm else {},
        text[fm.end() :] if fm else text,
    )


class Wiki:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.content = root / "content"
        assets = self.content / "assets"
        self.pages = [
            read_page(p)
            for p in sorted(self.content.rglob("*.md"))
            if assets not in p.parents
        ]
        self.notes = [p for p in self.pages if p.path.name != "index.md"]
        self.indexes = {
            p.path.parent: p for p in self.pages if p.path.name == "index.md"
        }
        self.folders = {
            d
            for d in self.content.rglob("*")
            if d.is_dir() and assets != d and assets not in d.parents
        }
        self.not_checked_out = {
            root / line[2:]
            for line in git(root, "ls-files", "-t").splitlines()
            if line.startswith("S ")
        }
        self.by_stem: dict[str, list[Page]] = defaultdict(list)
        self.by_alias: dict[str, list[Page]] = defaultdict(list)
        for page in self.notes:
            self.by_stem[page.stem].append(page)
            for alias in page.values("aliases"):
                self.by_alias[alias].append(page)

    def rel(self, page: Page) -> str:
        return page.path.relative_to(self.content).as_posix()

    def under(self, folder: str) -> list[Page]:
        return [p for p in self.notes if self.content / folder in p.path.parents]


def name_collisions(wiki: Wiki) -> Iterator[str]:
    for stem, pages in wiki.by_stem.items():
        if len(pages) > 1:
            yield f"two notes are named {stem!r}: {', '.join(map(wiki.rel, pages))}"
    for alias, pages in wiki.by_alias.items():
        owners = {wiki.rel(p) for p in [*pages, *wiki.by_stem.get(alias, [])]}
        if len(owners) > 1:
            yield f"the name {alias!r} means more than one page: {', '.join(sorted(owners))}"


def wikilinks(wiki: Wiki) -> Iterator[str]:
    targets = set(wiki.by_stem) | set(wiki.by_alias) | {d.name for d in wiki.folders}
    hero_aliases = {
        a: p.stem
        for p in wiki.under(PARTY)
        for a in p.values("aliases")
        if a not in wiki.by_stem
    }
    for page in wiki.notes:
        for m in WIKILINK.finditer(CODE.sub("", page.text)):
            inner, where = m.group(1), f"{wiki.rel(page)}: [[{m.group(1)}]]"
            target = re.split(r"[|#]", inner)[0].strip()
            if inner.count("|") > 1:
                yield f"{where}: two pipes"
            elif not target:
                continue
            elif "/" in target or target.endswith(".md"):
                yield f"{where}: link by note name only, no path and no .md"
            elif target not in targets:
                yield f"{where}: no such page"
            elif target in hero_aliases:
                yield f"{where}: link a hero by file name: [[{hero_aliases[target]}|{target}]]"


def images(wiki: Wiki) -> Iterator[str]:
    for page in wiki.pages:
        for m in IMAGE.finditer(CODE.sub("", page.body)):
            url = unquote(m.group(1).strip("<>")).split("#")[0]
            if "://" in url:
                continue
            file = Path(os.path.normpath(page.path.parent / url))
            if not file.exists() and file not in wiki.not_checked_out:
                yield f"{wiki.rel(page)}: image {url} does not exist"


def index_pages(wiki: Wiki) -> Iterator[str]:
    fix = "run `rpg-tools wiki update-indexes`"
    for folder in sorted({wiki.content, *wiki.folders}):
        index = wiki.indexes.get(folder)
        name = folder.relative_to(wiki.content).as_posix()
        if index is None:
            yield f"{name}: no index.md ({fix})"
            continue
        want = {
            p.stem: p.title
            for p in wiki.notes
            if p.path.parent == folder and not p.draft
        }
        for sub in wiki.folders:
            if (
                sub.parent == folder
                and sub in wiki.indexes
                and not wiki.indexes[sub].draft
            ):
                want[sub.relative_to(wiki.content).as_posix()] = wiki.indexes[sub].title
        listed = {
            m.group(1): m.group(2) or m.group(1) for m in LISTED.finditer(index.body)
        }
        for target in sorted(want.keys() - listed.keys()):
            yield f"{wiki.rel(index)}: {target} is not listed ({fix})"
        for target in sorted(listed.keys() - want.keys()):
            yield f"{wiki.rel(index)}: lists {target}, which is gone, moved or a draft ({fix})"
        if folder != wiki.content:
            for target in sorted(want.keys() & listed.keys()):
                if want[target] not in (listed[target], "index"):
                    yield f"{wiki.rel(index)}: {target} is titled {want[target]!r} now ({fix})"


def people(wiki: Wiki) -> Iterator[str]:
    root = wiki.content / NPCS
    folders = {d.name for d in wiki.folders if wiki.content / PEOPLE in d.parents}
    groups = wiki.indexes[root].values("groups") if root in wiki.indexes else []
    for page in wiki.under(PEOPLE):
        if page.path.parent == root:
            yield f"{wiki.rel(page)}: an NPC lives in one of the group folders of {NPCS}"
        for other in page.values("also_in"):
            if other not in folders:
                yield f"{wiki.rel(page)}: also_in names an unknown folder {other!r}"
            elif other == page.path.parent.name:
                yield f"{wiki.rel(page)}: also_in repeats the page's own folder {other!r}"
    for folder, index in wiki.indexes.items():
        if folder.parent == root and index.meta.get("group") not in groups:
            yield f"{wiki.rel(index)}: group must be one of {NPCS}/index.md groups: {', '.join(groups)}"


def sessions(wiki: Wiki) -> Iterator[str]:
    context = wiki.content / "Campaign_Context.md"
    arcs = (
        [
            (int(a), int(b or a))
            for a, b in ARC.findall(context.read_text(encoding="utf-8"))
        ]
        if context.exists()
        else []
    )
    for page in wiki.under(SESSIONS):
        name = SESSION_NAME.fullmatch(page.stem)
        if name is None:
            yield f"{wiki.rel(page)}: a session note is named 'Sesja N - Tytuł.md'"
        elif not page.draft and not any(a <= int(name.group(1)) <= b for a, b in arcs):
            yield (
                f"{wiki.rel(page)}: no arc of Campaign_Context.md covers it; the headings are "
                "'### Nazwa: podtytuł (Sesje X-Y)' or '### Nazwa (Sesja X)'"
            )
        for key, value in page.meta.items():
            if ASSET_FIELD.search(f"{key} {value}"):
                yield f"{wiki.rel(page)}: {key}: the site lists session files itself, drop the link"


def forbidden_files(files: Iterable[str]) -> Iterator[str]:
    for name in files:
        if FORBIDDEN_FILE.search(name) and name not in PUBLISHED_PDFS:
            yield f"{name}: this kind of file never goes into the public wiki"


def new_pages(wiki: Wiki, added: Iterable[str]) -> Iterator[str]:
    """The lead line is the subtitle on every card; older pages without one are left alone."""
    for page in wiki.under(PEOPLE):
        if f"content/{wiki.rel(page)}" not in added or page.stem in FOLDER_LIST_PAGES:
            continue
        lead = [
            ln
            for ln in page.body.splitlines()
            if ln.strip() and not ln.startswith("![")
        ][:1]
        if not lead or not re.fullmatch(r"_[^_].*_", lead[0].strip()):
            yield f"{wiki.rel(page)}: the first line under the image is one _italic_ sentence: who or what this is"


def unlinked_mentions(wiki: Wiki, added: Iterable[str]) -> Iterator[str]:
    """Pages that name a newly described person, in any Polish case, and never link them."""
    for person in wiki.under(NPCS):
        if f"content/{wiki.rel(person)}" not in added or len(person.stem) < 4:
            continue
        stems = [
            re.escape(re.sub(r"[aeiouyąęó]$", "", word)) for word in person.stem.split()
        ]
        name = re.compile(r"\b" + r"\w{0,4}\s+".join(stems) + r"\w{0,4}\b")
        for page in wiki.notes:
            links = {
                re.split(r"[|#]", m)[0].strip() for m in WIKILINK.findall(page.text)
            }
            if page is person or links & {person.stem, *person.values("aliases")}:
                continue
            if m := name.search(WIKILINK.sub("", page.body)):
                yield f"{wiki.rel(page)}: {m.group()!r} may be the new page [[{person.stem}]]: link the first mention"


def added_lines(wiki: Wiki, lines: Iterable[tuple[str, int, str]]) -> Report:
    report = Report()
    for path, number, line in lines:
        if (
            not path.startswith("content/")
            or not path.endswith(".md")
            or path.endswith("/index.md")
        ):
            continue
        folder = path.split("/")[1]
        if folder == "assets" or re.match(r"[\w-]+:|\s+- |> ", line):
            continue
        visible = re.sub(
            r"\[\[Sesja[^\]]*\]\]|<!--.*?-->|!?\[[^\]]*\]\([^)]*\)|„[^”]*”", "", line
        )
        if folder in ENTITY_DIRS:
            for m in OUT_OF_WORLD.finditer(visible):
                report.errors.append(
                    f"{path}:{number}: {m.group()!r} breaks the in-world voice"
                )
        if tics := sorted({m.group().lower() for m in TICS.finditer(visible)}):
            report.warnings.append(
                f"{path}:{number}: prose tic {', '.join(tics)}: rewrite unless it is needed"
            )
    return report


def git(root: Path, *args: str) -> str:
    cmd = ["git", "-C", str(root), "-c", "core.quotepath=false", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def diff_lines(diff: str) -> Iterator[tuple[str, int, str]]:
    path, number = "", 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[4:].removeprefix("b/").rstrip("\t")
        elif m := re.match(r"@@ -\S+ \+(\d+)", line):
            number = int(m.group(1))
        elif line.startswith("+"):
            yield path, number, line[1:]
            number += 1


def run(root: Path, base: str | None = None) -> Report:
    wiki = Wiki(root)
    report = Report()
    for check in (name_collisions, wikilinks, images, index_pages, people, sessions):
        report.errors += check(wiki)
    untracked = git(root, "ls-files", "--others", "--exclude-standard").splitlines()
    report.errors += forbidden_files([*git(root, "ls-files").splitlines(), *untracked])
    if base:
        fork = git(root, "merge-base", base, "HEAD").strip()
        lines = list(
            diff_lines(git(root, "diff", "-U0", "--no-renames", fork, "--", "content"))
        )
        for name in untracked:
            if name.startswith("content/") and name.endswith(".md"):
                text = (root / name).read_text(encoding="utf-8")
                lines += [(name, n, ln) for n, ln in enumerate(text.splitlines(), 1)]
        added = git(
            root, "diff", "--name-only", "--diff-filter=A", "-M", fork, "--", "content"
        ).splitlines()
        report.errors += new_pages(wiki, {*added, *untracked})
        report.warnings += unlinked_mentions(wiki, {*added, *untracked})
        changed = added_lines(wiki, lines)
        report.errors += changed.errors
        report.warnings += changed.warnings
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--base", help="also check the lines added since this ref")
    report = run(ROOT, parser.parse_args().base)
    for line in report.warnings:
        print(f"warning: {line}")
    for line in report.errors:
        print(f"error: {line}")
    print(f"content: {len(report.errors)} errors, {len(report.warnings)} warnings")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
