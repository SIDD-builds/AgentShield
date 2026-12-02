"""Build the course submission: dist/<TeamName>.zip

Layout (matches the professors' list):
  <TeamName>/
    README_SUBMISSION.md        what is where, how to run
    1_demo_video/               *.mp4 from submission/video/ (record it first)
    2_source_code/AgentShield/  every tracked + untracked-but-not-ignored repo file
    2_source_code/workflow/     LangGraph workflow export (JSON + Mermaid)
    3_report/AgentShield_Report.pdf

Usage: python scripts/make_submission.py TeamName
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

README = """# {team}: AgentShield submission

Prompt-injection red-team toolkit for AI agents. Repo: https://github.com/SIDD-builds/AgentShield

| Folder | Contents |
|---|---|
| 1_demo_video/ | end-to-end demo video{video_note} |
| 2_source_code/AgentShield/ | all source code, configs, tests, docs, benchmark results |
| 2_source_code/workflow/ | n8n_agentshield_workflow.json (n8n automation, import it), \
pipeline_graph.json / .mmd (LangGraph pipeline) |
| 3_report/ | AgentShield_Report.pdf (3 pages) |

## Run it

```bash
cd 2_source_code/AgentShield
make install && make test      # Python 3.11+
make demo                      # offline end-to-end run, no API key
make ui                        # Streamlit UI at http://localhost:8501
```

Dependencies are in `pyproject.toml`; the Docker sandbox is `docker-compose.yml`.
Key docs: README.md, docs/guides/demo_and_testing.md, docs/design/phase4_evaluate.md.
"""


def repo_files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    ).stdout.decode()
    return [ROOT / p for p in out.split("\0") if p and (ROOT / p).is_file()]


def build(team: str) -> Path:
    report = ROOT / "report" / "AgentShield_Report.pdf"
    if not report.exists():
        sys.exit("report/AgentShield_Report.pdf is missing: run `make report` first")
    videos = sorted((ROOT / "submission" / "video").glob("*.mp4"))

    stage = ROOT / "dist" / team
    shutil.rmtree(stage, ignore_errors=True)
    src = stage / "2_source_code" / "AgentShield"
    for f in repo_files():
        rel = f.relative_to(ROOT)
        if rel.parts[0] in {"dist", "submission"}:
            continue
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, src / rel)
    shutil.copytree(ROOT / "docs" / "workflow", stage / "2_source_code" / "workflow")
    shutil.copy2(  # the n8n automation export, next to the LangGraph one
        ROOT / "automation" / "n8n" / "agentshield_workflow.json",
        stage / "2_source_code" / "workflow" / "n8n_agentshield_workflow.json",
    )
    (stage / "3_report").mkdir(parents=True)
    shutil.copy2(report, stage / "3_report" / report.name)
    (stage / "1_demo_video").mkdir(parents=True)
    for v in videos:
        shutil.copy2(v, stage / "1_demo_video" / v.name)
    note = "" if videos else " (MISSING: put the .mp4 in submission/video/ and rebuild)"
    (stage / "README_SUBMISSION.md").write_text(README.format(team=team, video_note=note))

    zip_path = ROOT / "dist" / f"{team}.zip"
    zip_path.unlink(missing_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(stage.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(stage.parent))
    size = zip_path.stat().st_size / 1e6
    print(f"wrote {zip_path.relative_to(ROOT)} ({size:.1f} MB)")
    if not videos:
        print("WARNING: no demo video found in submission/video/ - the zip has no video yet")
    return zip_path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python scripts/make_submission.py TeamName")
    build(sys.argv[1])
