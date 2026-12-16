"""Offline integrity tests for skill frontmatter, internal links, and stale references."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SKILLS = ("goal-driver", "team")
MD_LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
CODE_REF = re.compile(r"`((?:\.\./)?(?:references|templates|adapters|team/references|team/templates|goal-driver/references)/[^`\s<>]+)`")
HEADING = re.compile(r"^#{1,6}\s+(.+)$", re.M)

FORBIDDEN_TERMS = (
    "calm rage dial",
    "performance management",
    "entropy swarm",
    "slop swarm",
    "measurement-sanity",
    "property-based-testing",
    "decision-log",
    "live trading",
    "paper/sandbox",
)


def slugify(heading):
    s = heading.strip().lower()
    s = re.sub(r"[`*_~]", "", s)
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s+", "-", s)
    return s


def parse_frontmatter(text):
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return None
    block = m.group(1)
    name_m = re.search(r"^name:\s*(.+)$", block, re.M)
    desc_m = re.search(r"^description:\s*(?:>\s*\n((?:\s+.+\n?)+)|(.+))$", block, re.M)
    name = name_m.group(1).strip().strip("\"'") if name_m else ""
    if desc_m:
        raw = desc_m.group(1) if desc_m.group(1) is not None else desc_m.group(2)
        desc = " ".join(ln.strip() for ln in raw.splitlines()).strip().strip("\"'")
    else:
        desc = ""
    return {"name": name, "description": desc}


class SkillFrontmatter(unittest.TestCase):
    def test_frontmatter_valid_and_concise(self):
        for skill in SKILLS:
            p = REPO / skill / "SKILL.md"
            fm = parse_frontmatter(p.read_text(encoding="utf-8"))
            self.assertIsNotNone(fm, f"{p} missing YAML frontmatter")
            self.assertEqual(fm["name"], skill)
            self.assertTrue(40 <= len(fm["description"]) <= 400, f"{skill} description len={len(fm['description'])}")
            self.assertNotIn("user picks models first", fm["description"].lower())


class DocLinksAndRefs(unittest.TestCase):
    def _all_md(self):
        return sorted(
            p for p in REPO.rglob("*.md")
            if ".git" not in p.parts and ".team" not in p.parts
        )

    def test_no_broken_internal_markdown_links(self):
        broken = []
        for md in self._all_md():
            text = md.read_text(encoding="utf-8")
            # Strip fenced code blocks before checking links
            cleaned = re.sub(r"```.*?```", "", text, flags=re.S)
            for target in MD_LINK.findall(cleaned):
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                path_part, _, anchor = target.partition("#")
                dest = (md.parent / path_part).resolve() if path_part else md.resolve()
                if not dest.exists():
                    broken.append((str(md.relative_to(REPO)), target, "missing target"))
                    continue
                if anchor and dest.is_file():
                    dest_cleaned = re.sub(r"```.*?```", "", dest.read_text(encoding="utf-8"), flags=re.S)
                    slugs = {slugify(h) for h in HEADING.findall(dest_cleaned)}
                    if anchor.lower() not in slugs:
                        broken.append((str(md.relative_to(REPO)), target, f"missing anchor #{anchor}"))
        self.assertEqual(broken, [], f"Broken internal links: {broken}")

    def test_skill_reference_paths_exist(self):
        missing = []
        for skill in SKILLS:
            skill_dir = REPO / skill
            for md in sorted(skill_dir.rglob("*.md")):
                cleaned = re.sub(r"```.*?```", "", md.read_text(encoding="utf-8"), flags=re.S)
                for ref in CODE_REF.findall(cleaned):
                    if "<" in ref or "*" in ref:
                        continue
                    # Backticked paths inside references/ or adapters/ may be relative to the skill root or the file itself.
                    candidates = [(md.parent / ref).resolve(), (skill_dir / ref).resolve()]
                    if not any(c.exists() for c in candidates):
                        missing.append((str(md.relative_to(REPO)), ref))
        self.assertEqual(missing, [], f"Missing referenced files in skill docs: {missing}")

    def test_no_removed_modes_or_personal_bleed(self):
        hits = []
        for md in self._all_md():
            if "evals" in md.parts:
                continue
            lower = md.read_text(encoding="utf-8").lower()
            for term in FORBIDDEN_TERMS:
                if term in lower:
                    hits.append((str(md.relative_to(REPO)), term))
        self.assertEqual(hits, [], f"Forbidden/stale terms found: {hits}")


if __name__ == "__main__":
    unittest.main()
