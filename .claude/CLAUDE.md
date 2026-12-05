# ge — Development Guide

## What this is

`ge` (GitHub Engineering) provides tools and Claude Code skills for working on GitHub issues, PRs, and discussions. The tools have both CLI and Python interfaces. The skills wrap those tools for use by AI agents.

## Architecture

- **`ge/util.py`** — Internal helpers: `gh` CLI wrapper, URL parsing, media extraction, `resolve_target()`
- **`ge/github.py`** — All GitHub API access via `gh` subprocess (never direct HTTP)
- **`ge/media.py`** — Image download, video frame extraction (ffmpeg), `describe_images()` (Claude API), `copy_images_to_clipboard()` (ImageMagick)
- **`ge/analysis.py`** — Freshness/staleness heuristics, recommendations
- **`ge/context.py`** — Orchestrates everything into structured context documents (markdown + JSON)
- **`ge/__init__.py`** — Public facade (`prepare()`, `resolve_target()`, etc.)
- **`ge/__main__.py`** — CLI via cw. SSOT: `_cli_commands` list
- **`ge/status.py`** — GitHub's native issue statuses (preview, 2026-11): `issue_status`, `set_issue_status` (REST `status` name; GraphQL `setIssueStatus` only for Duplicate), `issues_with_status` (search `status:"<name>"`), `planning_statuses`. Returns None where statuses are unavailable, so callers fall back on open/closed.
- **`ge/qa.py`** — Q&A via Discussions: `ask`, `questions` / `unanswered` / `answered`, `answer`, `close`. One Discussion per question in an answerable category; the answer is the marked one, else the latest reply `accept_reply` accepts (default: owner/member/collaborator, not the asker). GraphQL through `util.gh_graphql`; tests replay recorded replies from `tests/fixtures/qa/`.
- **`ge/provenance.py`** — Post provenance (#4 part 2): `relayed` posts are always the operator's; `ai` posts (qa writes, DecisionLog comments) are signed per `GE_POST_PROVENANCE` (`operator` default = unchanged, `footer`, `token` via `GE_AI_GH_TOKEN`). `resolve_settings` once per call site (fails early on a bad setting), then `sign`/`gh_env`; `is_ai_post`/`unsign` read posts back. `util.gh_api`/`gh_graphql` take `process_env=`. Any new AI-originated write takes a `provenance=` keyword and goes through `sign` and `gh_env`.
- **`ge/memory.py`** — GitHub-backed durable memory: `RoadmapStore`, `DecisionLog`, `TriageBacklog` (Mapping/Iterable facades over `gh`); `github_memory()` factory; local `.ge/cache/` snapshot.
- **`ge/run.py`** — Autonomous runner. `run_roadmap()` / `run_triage()` launch headless `claude -p` in a loop; permission mode (`auto` / `bypass`) is set here, not in any skill. So is each spawned session's scope (`SessionScope`: cwd (a warning when it is outside every package checkout), `--add-dir`s only for what the run edits, their `CLAUDE.md` files and any routing documents as first Reads, skills named in the prompt, `--model`/`--effort`); the run's result carries it (#9), but decision-log comments never do: they may land on a public repo, and the scope holds local paths.
- **`ge/data/skills/`** — Claude Code skills (symlinked into `.claude/skills/`). Includes `ge-autonomous-execution`, `ge-roadmap-execution`, and `ge-cross-repo-triage` for unattended runs.

## Conventions

- All GitHub access goes through the `gh` CLI — never raw HTTP. This gives us auth for free.
- Media types are detected from magic bytes, not file extensions.
- `ffmpeg` and `anthropic` are optional — features degrade gracefully.
- CLI uses `cw` for dispatch. Add new commands to `_cli_commands` in `__main__.py`.
- Tests use `@patch` for subprocess calls. Run with `pytest tests/`.

## Testing

```bash
python -m pytest tests/ -v
```

## Skills

Skills live in `ge/data/skills/` and are symlinked from `.claude/skills/`. Editing them in `ge/data/skills/` updates both locations (repo-local and globally installed via `ge install-skills`).
