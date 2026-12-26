"""tools/check_content.py: a healthy wiki passes and every rule trips on the mistake it is there for."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_content

HERO = "content/02-People/Bohaterowie/Orion Xul.md"
NPC = "content/02-People/NPCs/Mytros/Gaius.md"
SESSION = "content/01-Sessions/Sesja 1 - Start.md"

HEALTHY = {
    "content/index.md": "### [[01-Sessions|Sesje]]\n### [[02-People|Postacie]]\n### [[Campaign_Context]]\n",
    "content/Campaign_Context.md": "### Początek (Sesje 1-3)\n",
    "content/01-Sessions/index.md": "---\ntitle: Sesje\n---\n- [[Sesja 1 - Start|Sesja 1: Start]]\n",
    SESSION: "---\ntitle: 'Sesja 1: Start'\n---\n[[Orion Xul|Orion]] spotyka [[Gaius#Historia|Gaiusa]].\n",
    "content/02-People/index.md": (
        "---\ntitle: Postacie\n---\n- [[02-People/Bohaterowie|Bohaterowie]]\n- [[02-People/NPCs|NPC]]\n"
    ),
    "content/02-People/Bohaterowie/index.md": "---\ntitle: Bohaterowie\n---\n- [[Orion Xul]]\n",
    HERO: "---\naliases:\n  - Orion\n---\n_Paladyn._\n",
    "content/02-People/NPCs/index.md": "---\ntitle: NPC\ngroups:\n  - Miasta\n---\n- [[02-People/NPCs/Mytros|Mytros]]\n",
    "content/02-People/NPCs/Mytros/index.md": "---\ntitle: Mytros\ngroup: Miasta\n---\n- [[Gaius]]\n",
    NPC: "---\nalso_in: [Bohaterowie]\n---\n_Dowódca._\n",
}


def git(root: Path, *args: str) -> None:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", *identity, *args], cwd=root, check=True, capture_output=True)


class Content(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        for path, text in HEALTHY.items():
            self.write(path, text)
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "init")

    def write(self, path: str, text: str) -> None:
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def append(self, path: str, text: str) -> None:
        self.write(path, (self.root / path).read_text(encoding="utf-8") + text)

    def errors(self) -> str:
        return "\n".join(check_content.run(self.root, "HEAD").errors)

    def test_healthy_wiki_passes(self) -> None:
        report = check_content.run(self.root, "HEAD")
        self.assertEqual((report.errors, report.warnings), ([], []))

    def test_every_rule_trips(self) -> None:
        cases = {
            "broken link": (SESSION, "[[Nikt]]\n", "no such page"),
            "path in link": (SESSION, "[[Mytros/Gaius|Gaius]]\n", "no path and no .md"),
            "extension in link": (SESSION, "[[Gaius.md]]\n", "no path and no .md"),
            "two pipes": (SESSION, "[[Gaius|a|b]]\n", "two pipes"),
            "hero by short name": (SESSION, "[[Orion]]\n", "[[Orion Xul|Orion]]"),
            "missing image": (SESSION, "![x](../assets/x.webp)\n", "does not exist"),
            "out of world": (NPC, "Zginął na oczach graczy.\n", "in-world voice"),
            "NPC outside a group": (
                "content/02-People/NPCs/Luźny.md",
                "_Ktoś._\n",
                "group folders",
            ),
            "no lead line": (
                "content/02-People/NPCs/Mytros/Nowy.md",
                "## Opis\n",
                "_italic_ sentence",
            ),
            "unlisted note": (
                "content/02-People/NPCs/Mytros/Nowy.md",
                "_Ktoś._\n",
                "Nowy is not listed",
            ),
            "unknown also_in": (
                "content/02-People/NPCs/Mytros/B.md",
                "---\nalso_in: [X]\n---\n_B._\n",
                "unknown folder",
            ),
            "session without an arc": (
                "content/01-Sessions/Sesja 9 - Dalej.md",
                "Tekst.\n",
                "no arc",
            ),
            "session name": (
                "content/01-Sessions/Dziewiąta.md",
                "Tekst.\n",
                "is named",
            ),
            "session file link": (
                "content/01-Sessions/Sesja 2 - B.md",
                "---\ntranscript: ../assets/sessions/002/transcript.txt\n---\n",
                "lists session files itself",
            ),
            "folder without a group": (
                "content/02-People/NPCs/Nowe/index.md",
                "---\ntitle: Nowe\n---\n",
                "group must",
            ),
            "folder without an index": (
                "content/02-People/NPCs/Nowe/A.md",
                "_A._\n",
                "no index.md",
            ),
            "duplicate name": (
                "content/05-Lore/Gaius.md",
                "_G._\n",
                "two notes are named",
            ),
            "sourcebook": (
                "content/06-Rules/book.pdf",
                "x",
                "never goes into the public wiki",
            ),
            "site code": ("package.json", "{}", "never goes into the public wiki"),
        }
        for name, (path, text, message) in cases.items():
            with self.subTest(name):
                known = path in HEALTHY
                if known:
                    self.append(path, text)
                else:
                    self.write(path, text)
                self.assertIn(message, self.errors())
                if known:
                    self.write(path, HEALTHY[path])
                else:
                    (self.root / path).unlink()

    def test_image_left_out_of_a_sparse_checkout(self) -> None:
        image = "content/assets/sessions/001/film.webm"
        self.write(image, "x")
        self.append(SESSION, "![x](../assets/sessions/001/film.webm)\n")
        git(self.root, "add", "-A")
        patterns = ["/*", "!/content/assets/"]
        git(self.root, "sparse-checkout", "set", "--no-cone", *patterns)
        self.assertFalse((self.root / image).exists())
        self.assertEqual(self.errors(), "")
        git(self.root, "rm", "-q", "--cached", "--sparse", image)
        self.assertIn("does not exist", self.errors())

    def test_stale_index(self) -> None:
        (self.root / NPC).unlink()
        self.write(SESSION, "---\ntitle: Inny\n---\n")
        self.assertIn("lists Gaius, which is gone", self.errors())
        self.assertIn("is titled 'Inny' now", self.errors())

    def test_new_person_is_linked_where_they_are_named(self) -> None:
        self.write("content/02-People/NPCs/Mytros/Lesia.md", "_Posłanka._\n")
        self.append(NPC, "Słyszał o Lesi.\n")
        self.append(SESSION, "[[Lesia|Lesię]] uwolniono, a Lesia odeszła.\n")
        warnings = check_content.run(self.root, "HEAD").warnings
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn("Gaius.md: 'Lesi' may be the new page [[Lesia]]", warnings[0])

    def test_alias_owned_by_two_pages(self) -> None:
        self.write(NPC, "---\naliases: [Orion]\n---\n_Dowódca._\n")
        self.assertIn("means more than one page", self.errors())

    def test_drafts_stay_out_of_the_index(self) -> None:
        self.write(
            "content/01-Sessions/Sesja 9 - Szkic.md", "---\ndraft: true\n---\nTekst.\n"
        )
        self.assertEqual(self.errors(), "")

    def test_voice_and_tics_look_only_at_added_prose(self) -> None:
        self.append(
            NPC,
            "Zginął w [[Sesja 1 - Start]], a „gracze” to cytat.\nPotężny wojownik — niczym lew.\n",
        )
        report = check_content.run(self.root, "HEAD")
        self.assertEqual(report.errors, [])
        self.assertEqual(len(report.warnings), 1)
        self.assertIn("niczym, potężny, —", report.warnings[0])


if __name__ == "__main__":
    unittest.main()
