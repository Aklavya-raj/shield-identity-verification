"""The documents must agree with the code they describe."""

import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

from backend.config import Settings
from backend.database.models import Base
from backend.main import create_app

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"


def tracked(pattern: str) -> list[Path]:
    """Git's files and new ones, but nothing that Git ignores."""
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", pattern],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return [ROOT / name for name in listed.stdout.splitlines() if (ROOT / name).exists()]


def anchors(page: Path) -> set[str]:
    headings = re.findall(r"^#+ (.+)$", page.read_text(), re.M)
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in headings}


def test_every_link_in_the_documents_leads_somewhere() -> None:
    pages = tracked("*.md")
    assert len(pages) > 25
    broken = []
    for page in pages:
        text = re.sub(r"```.*?```", "", page.read_text(), flags=re.S)
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            if re.match(r"[a-z]+:", target):
                continue
            path, _, anchor = unquote(target).partition("#")
            found = (page.parent / path).resolve() if path else page
            if not found.exists() or (anchor and found.suffix == ".md" and anchor not in anchors(found)):
                broken.append(f"{page.relative_to(ROOT)}: {target}")
    assert broken == []


def test_the_api_document_lists_exactly_the_operations_there_are(tmp_path: Path) -> None:
    paths = create_app(Settings(database_path=tmp_path / "unused.db")).openapi()["paths"]
    real = {
        (f"{method.upper()} {path}", "Issuer" if operation.get("security") else "Open")
        for path, methods in paths.items()
        for method, operation in methods.items()
    }
    text = (DOCS / "API.md").read_text()
    written = re.findall(r"^\| `([A-Z]+ /\S*)` \| (Issuer|Open) \|", text, re.M)
    assert len(written) == len(set(written))
    assert set(written) == real
    assert f"{len(real)} operations" in text


def test_the_api_document_lists_every_error_code() -> None:
    text = (DOCS / "API.md").read_text()
    source = "\n".join(
        path.read_text() for path in (ROOT / "backend").rglob("*.py")
        if not {"tests", ".venv"} & set(path.relative_to(ROOT / "backend").parts)
    )
    codes = set(re.findall(r"(?:ApiError|error_response)\(\s*\d{3}, \"(\w+)\"", source))
    codes |= {f"{what}_not_found" for what in re.findall(r"not_found\(\"(\w+)\"\)", source)}
    assert len(codes) > 15
    assert {code for code in codes if f"`{code}`" not in text} == set()


def test_the_schema_diagram_matches_the_tables() -> None:
    diagram = (DOCS / "DIAGRAMS.md").read_text().split("erDiagram", 1)[1].split("```", 1)[0]
    drawn = {
        name: [line.split()[1] for line in body.strip().splitlines()]
        for name, body in re.findall(r"^  (\w+) \{\n(.*?)^  \}", diagram, re.M | re.S)
    }
    assert drawn == {t.name: [c.name for c in t.columns] for t in Base.metadata.tables.values()}


@pytest.mark.parametrize("status", ["Done", "Partly", "Changed", "Not done"])
def test_the_requirement_counts_are_right(status: str) -> None:
    text = (DOCS / "REQUIREMENTS.md").read_text()
    rows = re.findall(r"^\| \d+ \|[^|]+\| \*\*([^*]+)\*\* \|", text, re.M)
    claimed = re.search(rf"^\| \*\*{status}\*\* \|[^|]+\| (\d+) \|", text, re.M)
    assert claimed and rows.count(status) == int(claimed[1])


def test_each_finished_requirement_names_code_and_a_test() -> None:
    for line in (DOCS / "REQUIREMENTS.md").read_text().splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if re.match(r"\| \d+ \|", line) and len(cells) > 7 and cells[3] in ("**Done**", "**Partly**"):
            assert "](" in cells[4] and "test" in cells[5], cells[2]
