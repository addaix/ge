> built 2026-12-29 00:23 UTC from 9d2735c (main) · ge 0.1.37. Details: build_info.json

# index.html.md

# ge — GitHub Engineering for AI Agents

Tools and skills that let AI coding agents work on GitHub issues, PRs, and discussions intelligently.

Most GitHub engineering *can* be done from an AI agent console with `gh` and Python. But some tasks — fetching an issue with all its comments, downloading screenshots, extracting video frames, checking if the issue is stale or already fixed — burn tokens every time, with a different improvised solution each time. `ge` crystallizes these into deterministic tools with CLI and Python interfaces. More importantly, it wraps them into **AI skills** that agents can use directly, so you just say “work on issue #42” and the agent knows exactly what to do.

So that’s the order here: skills first (the intended interface), then the tools underneath (for when you want direct control).

```bash
pip install ge
ge install-skills   # register skills with Claude Code
```

## Skills — the main interface

`ge` ships Claude Code skills that teach the agent how to work on GitHub issues. After installing the package, register them globally:

```bash
ge install-skills
```

This creates symlinks in `~/.claude/skills/` pointing to the skills bundled with `ge`. From then on, tell your agent “work on THIS” — where THIS can be:

- **A GitHub URL:** `work on https://github.com/owner/repo/issues/42`
- **A bare number:** `work on issue #42` (assumes the current repo)
- **A repo+number:** `work on owner/repo#42`
- **A pre-prepared context folder:** `work on ~/.cache/ge/owner/repo/issue_42`

The agent resolves whatever you give it, **confirms** what it understood before proceeding, then:

1. **Loads or prepares** full context (body, comments, media, cross-references)
2. **Analyzes freshness** — is it stale? already fixed? has related merged PRs?
3. **Describes images** via the Claude API (or asks you to paste them as fallback)
4. **Asks you** before working on ambiguous or likely-resolved issues
5. **Works on the issue** — creates a branch, makes changes, submits a PR

Eight skills are installed:

| Skill                     | Purpose                                                                                       |
|---------------------------|-----------------------------------------------------------------------------------------------|
| `ge`                      | Full workflow — resolve target, confirm, prepare context, analyze, work                       |
| `ge-analyze`              | Quick triage — check if an issue is worth working on                                          |
| `ge-context`              | Context preparation — fetch and assemble structured documents                                 |
| `ge-autonomous-execution` | Behaviour policy for unattended runs (decide-and-log, don’t ask)                              |
| `ge-roadmap-execution`    | Drive a roadmap issue end-to-end, one task per iteration                                      |
| `ge-cross-repo-triage`    | Classify & resolve issues across repos (failing test → fix → PR)                              |
| `ge-write-issue`          | Authoring issues/comments people read — layering, asking, assigning                           |
| `ge-qa`                   | Ask a collaborator a question as a Q&A Discussion; find unanswered ones; read the answer back |

To remove the skills: `ge uninstall-skills`

### Installing skills with `gh skill`

The skills are also installable directly from GitHub with [`gh skill`](https://cli.github.com/manual/gh_skill) — no `pip install` required (you only need [the GitHub CLI, `gh`](https://cli.github.com/)). Install any single skill into Claude Code with:

```bash
gh skill install thorwhalen/ge <name> --agent claude-code
```

For example, `gh skill install thorwhalen/ge ge --agent claude-code` installs the main workflow skill.

| Skill                     | Description                                                                                                                                                                                                                                              |
|---------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `ge`                      | Use when asked to work on a GitHub issue, PR, or discussion. Resolves flexible input (URL, folder, number), confirms with the user, prepares context, and guides the workflow.                                                                           |
| `ge-analyze`              | Use when you need to check whether a GitHub issue or PR is still relevant, stale, or already resolved — without preparing full context or downloading media.                                                                                             |
| `ge-context`              | Use when you need to prepare, read, or refresh full context for a GitHub issue, PR, or discussion — fetching data, downloading media, and writing structured context documents.                                                                          |
| `ge-autonomous-execution` | Behavioural policy for running unattended. Use when launched in headless / auto-permission mode and there is no user available — converts every clarifying question into a logged decision so progress continues.                                        |
| `ge-roadmap-execution`    | Execute a roadmap of tasks end-to-end using GitHub as durable memory. Take the next todo task, do it, verify it, mark it done, log decisions, and repeat.                                                                                                |
| `ge-cross-repo-triage`    | Triage and resolve a cross-repo issue backlog — Phase A classifies and orders issues; Phase B executes them one at a time (failing test → confirm red → fix → confirm green → open PR).                                                                  |
| `ge-write-issue`          | Use when AUTHORING a GitHub issue, comment, or report that a human will read — especially a non-technical stakeholder or client. Covers layering detail with `<details>`, asking a question that gets answered, and assigning so someone is on the hook. |
| `ge-qa`                   | Use when an agent needs to ask a collaborator a question on GitHub and act on the answer later: one Discussion per question in the Q&A category, then find the unanswered ones, detect the answer and read it back.                                      |

## Q&A via Discussions

An agent that needs a collaborator’s answer asks it as a Discussion in the repository’s Q&A category, one Discussion per question, and reads the answer back on a later turn. The Q&A format gives each question a status an agent can read (open or closed, and a marked answer), which one comment per question in a shared thread would not.

```python
from ge import qa

qa.ask("owner/repo", "Squash or rebase for v2?", "Context...", mention=["ana"])
[q["title"] for q in qa.unanswered("owner/repo")]
for q in qa.answered("owner/repo"):  # open, with an answer
    print(q["answer"]["body"])
    qa.close("owner/repo", q["number"])
```

The marked answer counts first, then the latest reply (threaded replies included) from an owner, member or collaborator who is not the asker, unless the asker has replied since; `accept_reply=qa.replies_from("ana")` narrows it to one person. When the agent posts from the account that answers, mark the answer. CLI: `ge qa-ask`, `ge qa-list [--status answered]`, `ge qa-answer`, `ge qa-close`.

## Who an AI-authored post is signed as

ge’s posts are of two classes. A *relayed* post is the operator’s work, directed by them, and always goes out as the `gh` account, as written. An *ai* post is the agent’s own words: a question asked with `ge.qa`, a decision logged by `DecisionLog`. One setting, `GE_POST_PROVENANCE`, decides how an *ai* post is signed:

| `GE_POST_PROVENANCE`   | An AI-originated post is                                                                                                                                                                                                                                                                                                                                                                             |
|------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `operator` (default)   | posted by the `gh` account, as written: ge’s behaviour before the setting existed                                                                                                                                                                                                                                                                                                                    |
| `footer`               | posted by the `gh` account with an attribution footer, so readers, and `ge.qa`, can tell the agent’s posts from the operator’s on one account                                                                                                                                                                                                                                                        |
| `token`                | posted with the token in `GE_AI_GH_TOKEN`: a second account’s token, or a GitHub App installation token (the app is then the author). A token that expires (an App’s lasts an hour) comes from a provider instead: set `GE_AI_GH_TOKEN_CMD` to a command that prints a fresh one (run without a shell, cached 45 minutes), or pass `ProvenanceSettings(token_provider=...)`; each post asks it again |

In `footer` and `token` modes an AI post ends with a signature that starts with an invisible `<!-- ge:ai-post -->` marker. For a question posted that way, `ge.qa` tells the agent’s posts from people’s by that signature rather than by login, so when the agent asks the operator from the operator’s own account, the operator’s plain reply is the answer. A bad setting (an unknown mode, `token` without a token) fails when a `DecisionLog` is made or a question is asked, before anything is posted. Python: `ge.provenance.ProvenanceSettings`, passed as `provenance=` to `qa.ask`, `qa.close` and `DecisionLog`, or read from the environment.

## Autonomous execution

`ge` can drive Claude Code through a long body of work **without interrupting you**. State lives in GitHub (issues, comments) so each session can exit, the runner relaunches a fresh one, and progress resumes — context exhaustion is no longer a failure mode.

```bash
# Drive a roadmap issue to completion (one headless `claude -p` per task).
ge run-roadmap owner/repo <ROADMAP_ISSUE>

# Triage and resolve issues across several repos.
ge run-triage <TRACKING_REPO> <TRACKING_ISSUE> "owner/a,owner/b" --phase analyze
ge run-triage <TRACKING_REPO> <TRACKING_ISSUE> "owner/a,owner/b" --phase execute
```

The runner launches `claude` with `--permission-mode auto` by default; pass `--mode bypass` if you have explicitly authorised `--dangerously-skip-permissions`. Between iterations the session is *gone* — the next one rehydrates state from GitHub.

Each spawned session sees what the runner scopes for it. It starts in `--cwd` (default: the current directory), and that directory decides whose `CLAUDE.md` loads: give a package’s checkout. A cwd outside every git checkout (a projects root, a scratch working folder) loads none of the work’s instructions, so the runner warns about it. `--add-dirs a,b` adds directories the run must edit: their skills join the listing, but their `CLAUDE.md` files do not load, so the runner tells the session to Read them first. `--read-first` names further routing documents (relative to the cwd), `--skills` the skills to load by name, and `--model` / `--effort` pass through to `claude`. The JSON result carries the scope, for diagnosing a run later.

```bash
ge run-roadmap owner/repo 12 --cwd ~/proj/pkg --add-dirs ~/proj/lib --skills pkg-dev --model sonnet --effort high
```

### When to use claude-code-action instead

[claude-code-action](https://github.com/anthropics/claude-code-action) (and the Copilot coding agent) run one issue in one repository on a hosted runner. Reach for it when the work is a single issue, no machine of yours needs to be awake, and the skills it needs live in that repository (or in a plugin marketplace). Both run the same agent, Claude Code: the difference is where it runs and what it can see, not the model.

`ge run-roadmap` / `ge run-triage` are for a *sequence* of tasks, possibly across repositories, run from your own checkout with your user-level skills and sibling packages, on your subscription, with no secret stored in each repo. A hosted run could become an executor behind the runner (the seam is `_spawn_claude` in `ge/run.py`); that is not built until someone wants it.

### The memory model

| Store           | Backing                                                                                                                                                    | Use for                                           |
|-----------------|------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------|
| `RoadmapStore`  | A *roadmap issue* whose body holds a markdown task list between `<!-- ge:roadmap:begin -->` / `end`. Checkboxes render as GitHub’s task-list progress bar. | Roadmap of tasks; agent-modifiable.               |
| `DecisionLog`   | Tagged comments (`<!-- ge:decision -->`) on an issue or PR.                                                                                                | Significant decisions and course-corrections.     |
| `TriageBacklog` | A *tracking issue* whose body holds a JSON block keyed by `owner/repo#N`.                                                                                  | Cross-repo triage with explicit resolution order. |

GitHub is the single source of truth; the `.ge/cache/` snapshot is hydrate-only (gitignored).

```python
import ge

mall = ge.github_memory(
    "owner/repo",
    roadmap_issue=1,
    decisions_target=1,
    triage_issue=9,
)
roadmap = mall["roadmap"]
roadmap.next_todo()  # next "- [ ]" task
roadmap.append("New task")  # adds "- [ ] New task"

mall["decisions"].append("Used X over Y", rationale="cheaper")
mall["triage"]["owner/repoA#42"] = ge.TriageEntry(
    ref="owner/repoA#42",
    verdict=ge.TriageVerdict.fixable,
    order=1,
)
```

CLI equivalents: `ge roadmap-show`, `ge roadmap-next`, `ge roadmap-set`, `ge roadmap-append`, `ge decision-log`, `ge decisions-show`, `ge triage-set`, `ge triage-show`, `ge check-requirements`.

## Tools — what the skills use under the hood

Everything below is what the skills orchestrate automatically. You can use any of it directly via CLI or Python.

### What `ge prepare` does

Fetches an issue or PR and assembles **everything** an agent needs:

- **Issue/PR body and all comments** — with media URLs rewritten to local paths
- **Images downloaded** — screenshots, mockups, error captures (auto-detected from content)
- **Video frames extracted** — via ffmpeg scene detection
- **AI image descriptions** — images described via Claude API, embedded in the context document
- **Freshness analysis** — staleness, related merged PRs, resolution signals
- **Cross-references** — commits and PRs that mention this issue

All via `gh` CLI, so private repos just work.

### Quick start

```bash
ge prepare owner/repo --number 42
ge prepare https://github.com/owner/repo/pull/7
ge analyze-issue owner/repo 42
```

### Requirements

- **`gh` CLI** — installed and authenticated (`gh auth login`)
- **Python 3.10+**
- **`ffmpeg`** — optional, for video frame extraction
- **`anthropic`** — optional, for AI-powered image descriptions (`pip install anthropic` + set `ANTHROPIC_API_KEY`)
- **ImageMagick** — optional, for clipboard montage (`brew install imagemagick` on macOS)

### CLI commands

```default
ge prepare <repo> --number <N>              Full context (auto-detects issue/PR/discussion)
ge prepare <url>                           Full context from a GitHub URL
ge prepare-discussion <repo> --number <N>  Full context for a GitHub Discussion
ge analyze-issue <repo> <N>                Freshness analysis (JSON, no download)
ge analyze-pr <repo> <N>                   PR review analysis with CI status (JSON)
ge fetch-issue <repo> <N>                  Raw issue JSON
ge fetch-pr <repo> <N>                     Raw PR JSON
ge fetch-discussion <repo> <N>             GitHub Discussion JSON
ge media <file.md>                 Download media from markdown
ge video-frames <video>            Extract frames (scene detection by default)
ge describe-images <img>...        Describe images via Claude API (vision)
ge copy-images <img>...            Create montage + copy to clipboard (macOS)
ge resolve <target>                Resolve a URL, folder, or number to structured target
ge status <repo> <N>               An issue's native status (Backlog, Todo, In progress, ...)
ge set-status <repo> <N> <status>  Set it; GitHub closes/reopens to match (e.g. in-progress, done)
ge in-status <status> --owner <o>  Issues in one status across an owner (or --repo)
ge file-batch <records.json> <repo>  File related issues: dependency order, {#KEY} refs, blocked_by edges (resumable)
ge install-skills                  Register skills with Claude Code (~/.claude/skills/)
ge uninstall-skills                Remove ge skill symlinks
```

### Python API

```python
import ge

# Prepare full context
ctx = ge.prepare("https://github.com/owner/repo/issues/42")
ctx = ge.prepare_issue("owner/repo", 42)
ctx = ge.prepare_pr("owner/repo", 7)
ctx = ge.prepare_discussion("owner/repo", 5)

# Just analysis (no download)
analysis = ge.analyze_issue("owner/repo", 42)

# Resolve flexible input
target = ge.resolve_target("#42", current_repo="owner/repo")

# File a batch of related issues (records from any source; resumable via the map file)
from ge.batch import file_issues

state = file_issues(
    [
        {"key": "A", "title": "Parser", "body": "First piece."},
        {"key": "B", "title": "Printer", "body": "Uses {#A}.", "depends_on": ["A"]},
    ],
    "owner/repo",
    map_path="filed.json",
)
state["issues"]["B"]["number"]  # the issue B became; B is blocked_by A on GitHub

# Image tools
from ge.media import describe_images, copy_images_to_clipboard

text = describe_images("screenshot.png", "error.jpg")
path = copy_images_to_clipboard("img1.png", "img2.png")
```

### Image analysis

When `ge prepare` runs, it downloads images and — if `anthropic` is installed — automatically sends them to the Claude API for visual analysis. The descriptions are embedded in the context document under “Image Descriptions (AI-generated)”.

```bash
pip install anthropic
export ANTHROPIC_API_KEY=sk-ant-...
```

To disable: `ge prepare owner/repo --number 42 -d`

Standalone:

```bash
ge describe-images screenshot.png error.jpg
ge describe-images frame1.jpg frame2.jpg --prompt "What changed between these frames?"
ge copy-images screenshot1.png screenshot2.png   # montage + clipboard (macOS)
```

## Project structure

```default
ge/
├── __init__.py      # Facade: prepare(), resolve_target(), install_skills(), etc.
├── __main__.py      # CLI via cw (SSOT: _cli_commands list)
├── github.py        # GitHub API via `gh` CLI subprocess
├── media.py         # Image download, video frames, describe_images, clipboard montage
├── analysis.py      # Staleness/freshness/relevance analysis
├── context.py       # Assembles everything into context docs
├── util.py          # Internal helpers: gh wrapper, URL parsing, resolve_target
├── memory.py        # GitHub-backed memory: RoadmapStore, DecisionLog, TriageBacklog
├── run.py           # Autonomous runner: launches `claude` in a loop
├── batch.py         # File a batch of related issues with dependency edges
├── status.py        # GitHub's native issue statuses: read, set, search
├── qa.py            # Q&A via Discussions: ask, find unanswered, read the answer
└── data/skills/     # Claude Code skills (symlinked by install-skills)
    ├── ge/                     # Full workflow skill
    ├── ge-analyze/             # Triage/staleness skill
    ├── ge-context/             # Context preparation skill
    ├── ge-autonomous-execution/  # Unattended-mode behaviour policy
    ├── ge-roadmap-execution/     # Drive a roadmap issue end-to-end
    ├── ge-cross-repo-triage/     # Multi-repo triage and resolution
    ├── ge-write-issue/           # Authoring issues for human readers
    └── ge-qa/                    # Ask on GitHub, act on the answer
```


# api.html.md

# API reference

| [`ge`](_autosummary/ge.html.md#module-ge)   | ge: GitHub Engineering tools for AI agents.   |
|-----------------------------------------------------------------|-----------------------------------------------|


# _autosummary/ge.html.md

# ge

ge: GitHub Engineering tools for AI agents.

Reduces boilerplate when working on GitHub issues and PRs with AI coding agents.
Fetches context, downloads media, checks freshness, and assembles everything
into a structured document the agent can consume.

Usage:

```default
import ge

# Prepare full context for an issue
ctx = ge.prepare_issue('owner/repo', 42)

# Prepare full context for a PR
ctx = ge.prepare_pr('owner/repo', 7)

# Or from a full URL
ctx = ge.prepare('https://github.com/owner/repo/issues/42')
```

### Functions

| [`issue_status`](_autosummary/ge.html.md#ge.issue_status)(repo, number)                         | The issue's status name, or `None` when it has none or statuses are not available for this repository.                                                                                                                                        |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`set_issue_status`](_autosummary/ge.html.md#ge.set_issue_status)(repo, number, status, \*[, ...])  | Set an issue's status; GitHub closes or reopens it to match.                                                                                                                                                                                  |
| [`issues_with_status`](_autosummary/ge.html.md#ge.issues_with_status)(status, \*[, repo, owner, ...]) | Yield issues in one status, across a repository or a whole owner.                                                                                                                                                                             |
| [`planning_statuses`](_autosummary/ge.html.md#ge.planning_statuses)(owner)                           | The statuses available to an owner's repositories, in display order, as `[{'id', 'name', 'category', 'state', 'state_reason'}]` (`id` is the GraphQL node id); `None` when issue statuses are not available to that owner, or cannot be read. |
| [`prepare`](_autosummary/ge.html.md#ge.prepare)(url_or_spec[, number, output_dir, ...])    | Prepare context from a GitHub URL or repo+number.                                                                                                                                                                                             |
| [`prepare_issue`](_autosummary/ge.html.md#ge.prepare_issue)(repo, number, \*[, output_dir, ...]) | Prepare full context for working on a GitHub issue.                                                                                                                                                                                           |
| [`prepare_pr`](_autosummary/ge.html.md#ge.prepare_pr)(repo, number, \*[, output_dir, ...])    | Prepare full context for working on or reviewing a GitHub PR.                                                                                                                                                                                 |
| [`prepare_discussion`](_autosummary/ge.html.md#ge.prepare_discussion)(repo, number, \*[, ...])        | Prepare full context for a GitHub Discussion.                                                                                                                                                                                                 |
| [`analyze_issue`](_autosummary/ge.html.md#ge.analyze_issue)(repo, number, \*[, ...])             | Analyze an issue for staleness and current relevance.                                                                                                                                                                                         |
| [`analyze_pr`](_autosummary/ge.html.md#ge.analyze_pr)(repo, number)                           | Analyze a PR for review context and merge readiness.                                                                                                                                                                                          |
| [`get_issue`](_autosummary/ge.html.md#ge.get_issue)(repo, number)                            | Fetch a GitHub issue with body, labels, assignees, state, etc.                                                                                                                                                                                |
| [`get_pr`](_autosummary/ge.html.md#ge.get_pr)(repo, number)                               | Fetch a GitHub pull request with body, diff stats, merge state, etc.                                                                                                                                                                          |
| [`get_comments`](_autosummary/ge.html.md#ge.get_comments)(repo, number)                         | Fetch all comments on an issue or PR.                                                                                                                                                                                                         |
| [`get_pr_diff`](_autosummary/ge.html.md#ge.get_pr_diff)(repo, number)                          | Fetch the raw diff of a PR.                                                                                                                                                                                                                   |
| [`get_discussion`](_autosummary/ge.html.md#ge.get_discussion)(repo, number)                       | Fetch a GitHub Discussion via GraphQL (discussions aren't in REST API).                                                                                                                                                                       |
| [`find_related_prs`](_autosummary/ge.html.md#ge.find_related_prs)(repo, issue_number)               | Find PRs that reference or close this issue.                                                                                                                                                                                                  |
| [`find_related_commits`](_autosummary/ge.html.md#ge.find_related_commits)(repo, issue_number, \*)       | Find recent commits that reference this issue number.                                                                                                                                                                                         |
| [`process_all_media`](_autosummary/ge.html.md#ge.process_all_media)(markdown[, output_dir])          | Download all media and extract video frames.                                                                                                                                                                                                  |
| [`extract_video_frames`](_autosummary/ge.html.md#ge.extract_video_frames)(video_path, \*[, ...])        | Extract representative frames from a video file using ffmpeg.                                                                                                                                                                                 |
| [`describe_images`](_autosummary/ge.html.md#ge.describe_images)(\*image_paths[, prompt, ...])      | Use the Claude API to describe images, returning a text description.                                                                                                                                                                          |
| [`copy_images_to_clipboard`](_autosummary/ge.html.md#ge.copy_images_to_clipboard)(\*image_paths[, ...])     | Create a montage of images and copy it to the macOS clipboard.                                                                                                                                                                                |
| [`resolve_target`](_autosummary/ge.html.md#ge.resolve_target)(user_input, \*[, current_repo])     | Resolve flexible user input into a structured target for ge workflows.                                                                                                                                                                        |
| [`install_skills`](_autosummary/ge.html.md#ge.install_skills)(\*[, target_dir])                   | Symlink ge skills into ~/.claude/skills/ for global discovery.                                                                                                                                                                                |
| [`uninstall_skills`](_autosummary/ge.html.md#ge.uninstall_skills)(\*[, target_dir])                 | Remove ge skill symlinks from ~/.claude/skills/.                                                                                                                                                                                              |
| [`github_memory`](_autosummary/ge.html.md#ge.github_memory)(repo, \*[, roadmap_issue, ...])      | Bundle the three stores into a "mall" dict keyed by name.                                                                                                                                                                                     |
| [`check_requirements`](_autosummary/ge.html.md#ge.check_requirements)(\*[, require_project_scope])    | Verify external prerequisites for the memory layer.                                                                                                                                                                                           |

### Classes

| [`RoadmapStore`](_autosummary/ge.html.md#ge.RoadmapStore)(repo, issue_number, \*[, cache_dir])   | A `MutableMapping[task_id, TaskRecord]` over a roadmap issue.                              |
|------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------|
| [`DecisionLog`](_autosummary/ge.html.md#ge.DecisionLog)(repo, target_number, \*[, ...])         | Append-only iterable of [`Decision`](_autosummary/ge.html.md#ge.Decision) records. |
| [`TriageBacklog`](_autosummary/ge.html.md#ge.TriageBacklog)(repo, tracking_issue, \*[, ...])      | Cross-repo triage backlog.                                                                 |
| [`TaskState`](_autosummary/ge.html.md#ge.TaskState)(\*values)                                 | Roadmap task lifecycle state.                                                              |
| [`TaskRecord`](_autosummary/ge.html.md#ge.TaskRecord)(id, title[, state, metadata])            | A single roadmap task.                                                                     |
| [`TriageVerdict`](_autosummary/ge.html.md#ge.TriageVerdict)(\*values)                             | Triage classification for an issue.                                                        |
| [`TriageEntry`](_autosummary/ge.html.md#ge.TriageEntry)(ref, verdict[, order, ...])             | A cross-repo triage backlog entry.                                                         |
| [`Decision`](_autosummary/ge.html.md#ge.Decision)(summary[, rationale, metadata, ...])       | A logged decision (rendered as a tagged comment on an issue/PR).                           |

### *class* ge.Decision(summary, rationale='', metadata=dict(), created_at=None, url=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A logged decision (rendered as a tagged comment on an issue/PR).

### *class* ge.DecisionLog(repo, target_number, `*`, cache_dir=None, provenance=None)

Bases: [`Iterable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Iterable)

Append-only iterable of [`Decision`](_autosummary/ge.html.md#ge.Decision) records.

Backed by issue/PR comments tagged with `<!-- ge:decision -->` on a
single target (issue or PR). Iteration fetches all comments from
GitHub, filters by tag, and yields parsed decisions in chronological
order.

Significant choices and course-corrections should be appended here so
they survive into future sessions. Micro-decisions belong in local
scratch and should be summarised at handover.

#### append(summary, `*`, rationale='', metadata=None)

Post a tagged comment recording this decision.

Returns the [`Decision`](_autosummary/ge.html.md#ge.Decision) (with `url` and `created_at`
populated from the GitHub response on success).

* **Return type:**
  [`Decision`](_autosummary/ge.memory.html.md#ge.memory.Decision)

### *class* ge.RoadmapStore(repo, issue_number, `*`, cache_dir=None)

Bases: [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)

A `MutableMapping[task_id, TaskRecord]` over a roadmap issue.

Iteration yields task ids in roadmap order. Mutations rewrite the
roadmap issue body in place; the local cache is updated on success.

Initialise via [`github_memory()`](_autosummary/ge.html.md#ge.github_memory) or directly with `(repo, issue)`.
The roadmap issue body should contain (or will be augmented with) a
block:

```default
<!-- ge:roadmap:begin -->
- [ ] Task one
- [x] Task two
<!-- ge:roadmap:end -->
```

Tasks outside the block are ignored.

#### append(title, `*`, state=TaskState.todo)

Add a new task to the end of the roadmap.

* **Return type:**
  [`TaskRecord`](_autosummary/ge.memory.html.md#ge.memory.TaskRecord)

#### hydrate()

Refresh the local cache from GitHub and return the current task list.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`TaskRecord`](_autosummary/ge.memory.html.md#ge.memory.TaskRecord)]

#### next_todo()

Return the first `todo` task in roadmap order, or None.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`TaskRecord`](_autosummary/ge.memory.html.md#ge.memory.TaskRecord)]

### *class* ge.TaskRecord(id, title, state=TaskState.todo, metadata=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A single roadmap task.

`id` is a stable slug derived from the title. `metadata` holds any
extra agent-attached fields (e.g. links to PRs).

### *class* ge.TaskState(\*values)

Bases: [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Roadmap task lifecycle state.

### *class* ge.TriageBacklog(repo, tracking_issue, `*`, cache_dir=None)

Bases: [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)

Cross-repo triage backlog.

Keys are issue refs of the form `"owner/repo#N"`; values are
[`TriageEntry`](_autosummary/ge.html.md#ge.TriageEntry). Iteration order is the agent-chosen resolution
order (the `order` field).

Backed by a *tracking issue* whose body holds a JSON block between
`<!-- ge:triage:begin -->` / `end`. This keeps the implementation
free of GraphQL/Project dependencies while preserving full cross-repo
semantics — fully-qualified refs do the heavy lifting.

Switching to a GitHub Project backend later is a swap of this class’s
I/O methods; the public interface stays the same.

### *class* ge.TriageEntry(ref, verdict, order=0, rationale='', metadata=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A cross-repo triage backlog entry.

### *class* ge.TriageVerdict(\*values)

Bases: [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Triage classification for an issue.

### ge.analyze_issue(repo, number, `*`, stale_claim_days=14)

Analyze an issue for staleness and current relevance.

Returns a dict with:

> - state: open/closed
> - state_reason: completed / not_planned / duplicate / reopened, or None
> - status: GitHub’s native status (Backlog, Todo, In progress, …), or None
> - age_days: days since creation
> - last_activity_days: days since last comment/event
> - labels: list of label names
> - related_prs: PRs that reference this issue
> - related_commits: commits mentioning this issue
> - referenced_files: files mentioned in the issue body
> - signals: list of human-readable observations about freshness
> - recommendation: ‘proceed’, ‘investigate’, ‘iceboxed’ or ‘likely_resolved’

An open issue labelled `icebox` (`ICEBOX_LABEL`) was put off on purpose:
kept open, out of the lists until a revisit date. Its recommendation is
`iceboxed`, so a worker asks before taking it up.

```pycon
>>> # analysis = analyze_issue('owner/repo', 42)
```

### ge.analyze_pr(repo, number)

Analyze a PR for review context and merge readiness.

Returns a dict with state, review status, CI signals, conflicts, etc.

```pycon
>>> # analysis = analyze_pr('owner/repo', 7)
```

### ge.check_requirements(`*`, require_project_scope=False)

Verify external prerequisites for the memory layer.

Returns a dict `{"ok": bool, "gh": ..., "auth": ..., "scopes": [...],
"missing": [...]}`. Raises `EnvironmentError` with actionable
install instructions if a hard requirement is missing.

Set `require_project_scope=True` if you plan to swap the triage
backend to a GitHub Project.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### ge.copy_images_to_clipboard(\*image_paths, tile='3x', geometry='800x600+10+10', montage_path=None)

Create a montage of images and copy it to the macOS clipboard.

Combines multiple images into a single grid image using ImageMagick,
then copies it to the clipboard via `osascript` so the user can
paste it into Claude Code with Cmd+V.

* **Parameters:**
  * **\*image_paths** – Paths to image files to combine.
  * **tile** – Montage tile layout (e.g. ‘3x’ for 3 columns).
  * **geometry** – Tile geometry (size+padding).
  * **montage_path** – Where to save the montage file. Defaults to
    `/tmp/ge_montage.png`.
* **Returns:**
  Path to the montage file.
* **Return type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

```pycon
>>> # path = copy_images_to_clipboard('img1.png', 'img2.png')
```

### ge.describe_images(\*image_paths, prompt='Describe what you see in these images in detail. If they appear to be screenshots of a bug or UI issue, describe the problem visible.', model='claude-sonnet-4-5-20250514', max_tokens=4096)

Use the Claude API to describe images, returning a text description.

Requires the `anthropic` package and a valid `ANTHROPIC_API_KEY`.

* **Parameters:**
  * **\*image_paths** – One or more paths to image files.
  * **prompt** – The text prompt sent alongside the images.
  * **model** – Claude model to use for vision analysis.
  * **max_tokens** – Maximum tokens in the response.
* **Returns:**
  The model’s textual description of the images.
* **Return type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

```pycon
>>> # description = describe_images('screenshot.png', 'error.jpg')
```

### ge.extract_video_frames(video_path, `*`, n_frames=5, output_dir=None, mode='scene', scene_threshold=0.3)

Extract representative frames from a video file using ffmpeg.

Two modes are available:

- `mode='scene'` (default): Uses ffmpeg’s scene change detection filter
  to extract frames where visual content actually changes. Better for bug
  reproduction videos where you want one frame per distinct UI state.
  `scene_threshold` controls sensitivity (0.0–1.0, lower = more frames).
  Falls back to ‘uniform’ if scene detection yields no frames.
- `mode='uniform'`: Extracts `n_frames` evenly-spaced frames.

Returns list of paths to extracted frame images (JPEG).

```pycon
>>> # frames = extract_video_frames('demo.mp4')
>>> # frames = extract_video_frames('demo.mp4', mode='uniform', n_frames=5)
```

### ge.find_related_commits(repo, issue_number, `*`, limit=20)

Find recent commits that reference this issue number.

```pycon
>>> # commits = find_related_commits('owner/repo', 42)
```

### ge.find_related_prs(repo, issue_number)

Find PRs that reference or close this issue.

Uses the timeline API to find cross-referenced PRs, and also searches
for PRs mentioning the issue number.

```pycon
>>> # prs = find_related_prs('owner/repo', 42)
```

### ge.get_comments(repo, number)

Fetch all comments on an issue or PR.

```pycon
>>> # comments = get_comments('owner/repo', 42)
```

### ge.get_discussion(repo, number)

Fetch a GitHub Discussion via GraphQL (discussions aren’t in REST API).

```pycon
>>> # disc = get_discussion('owner/repo', 5)
```

### ge.get_issue(repo, number)

Fetch a GitHub issue with body, labels, assignees, state, etc.

```pycon
>>> # issue = get_issue('owner/repo', 42)
```

### ge.get_pr(repo, number)

Fetch a GitHub pull request with body, diff stats, merge state, etc.

```pycon
>>> # pr = get_pr('owner/repo', 7)
```

### ge.get_pr_diff(repo, number)

Fetch the raw diff of a PR.

```pycon
>>> # diff = get_pr_diff('owner/repo', 7)
```

### ge.github_memory(repo, `*`, roadmap_issue=None, decisions_target=None, triage_issue=None, cache_dir=None)

Bundle the three stores into a “mall” dict keyed by name.

Each store is only constructed if its target was provided. `roadmap`
requires `roadmap_issue`; `decisions` requires `decisions_target`
(the issue or PR number where decisions are logged); `triage`
requires `triage_issue` (the tracking issue holding the JSON block).

```pycon
>>> # mall = github_memory('owner/repo', roadmap_issue=1, decisions_target=1)
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`object`](https://docs.python.org/3/builtins/functions.html#object)]

### ge.install_skills(`*`, target_dir=None)

Symlink ge skills into ~/.claude/skills/ for global discovery.

Creates symlinks from `target_dir/<skill>` to the skill folders bundled
with the ge package.  Existing correct symlinks are left alone; a warning
is printed if a symlink points elsewhere.

* **Parameters:**
  **target_dir** – Destination directory.  Defaults to `~/.claude/skills/`.

### ge.issue_status(repo, number)

The issue’s status name, or `None` when it has none or statuses are
not available for this repository.

```pycon
>>> # issue_status('owner/repo', 42)  # -> 'In progress'
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### ge.issues_with_status(status, `*`, repo=None, owner=None, extra_query='', limit=100, statuses=('Backlog', 'Todo', 'In progress', 'In review', 'Done', 'Not planned', 'Duplicate'))

Yield issues in one status, across a repository or a whole owner.

Each item is `{'repo', 'number', 'title', 'url', 'status', 'state',
'updated_at', 'assignees', 'labels'}`, most recently updated first.
`extra_query` adds search terms (`'label:bug'`, `'updated:<2026-11-01'`).
At most `SEARCH_RESULT_CAP` results are reachable through search.

```pycon
>>> # list(issues_with_status('In progress', owner='octocat'))
```

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/typing.html#typing.Iterator)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.planning_statuses(owner)

The statuses available to an owner’s repositories, in display order, as
`[{'id', 'name', 'category', 'state', 'state_reason'}]` (`id` is the
GraphQL node id); `None` when issue statuses are not available to that
owner, or cannot be read.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`list`](https://docs.python.org/3/builtins/stdtypes.html#list)]

### ge.prepare(url_or_spec, number=None, `*`, output_dir=None, describe_media=True, \*\*kwargs)

Prepare context from a GitHub URL or repo+number.

Automatically detects whether it’s an issue, PR, or discussion: a URL says so
itself; for a *number* with `'owner/repo'` or an `/issues/` URL, GitHub is
asked. An error
other than “not found” (no access, rate limit, no network) is raised as it is.

When `describe_media` is True (default) and the `anthropic` package
is available, downloaded images are described via the Claude API so
the agent gets visual context without manual image pasting.

```pycon
>>> # ctx = ge.prepare('https://github.com/owner/repo/issues/42')
>>> # ctx = ge.prepare('owner/repo', 42)
>>> # ctx = ge.prepare('https://github.com/owner/repo/discussions/5')
```

### ge.prepare_discussion(repo, number, `*`, output_dir=None, download_media_flag=True, describe_media=True)

Prepare full context for a GitHub Discussion.

Fetches the discussion and its comments via GraphQL, downloads media,
and writes a context document.

```pycon
>>> # ctx = prepare_discussion('owner/repo', 5)
```

### ge.prepare_issue(repo, number, `*`, output_dir=None, download_media_flag=True, describe_media=True)

Prepare full context for working on a GitHub issue.

Fetches the issue, comments, media, and performs staleness analysis.
Writes a context document and manifest to output_dir.

When `describe_media` is True (default) and the `anthropic` package
is installed with `ANTHROPIC_API_KEY` set, downloaded images are sent
to the Claude API for automated description.  The description is included
in the context document so the agent has visual context without manual
image pasting.

Returns dict with all assembled context.

```pycon
>>> # ctx = prepare_issue('owner/repo', 42)
```

### ge.prepare_pr(repo, number, `*`, output_dir=None, download_media_flag=True, include_diff=True, describe_media=True)

Prepare full context for working on or reviewing a GitHub PR.

```pycon
>>> # ctx = prepare_pr('owner/repo', 7)
```

### ge.process_all_media(markdown, output_dir=None)

Download all media and extract video frames.

Returns a dict with:

> - url_map, manifest, rewritten_markdown (from download_media)
> - video_frames: {video_local_path: [frame_paths]}
> - images: list of local image paths (for user to paste into agent)
> - all_visual_files: combined list of images + video frames
```pycon
>>> # result = process_all_media(issue_body)
```

### ge.resolve_target(user_input, `*`, current_repo=None)

Resolve flexible user input into a structured target for ge workflows.

Accepts any of these forms:

> - A GitHub URL: `https://github.com/owner/repo/issues/42`
> - A folder path to pre-prepared context: `~/.cache/ge/owner/repo/issue_42`
> - A bare number: `42` or `#42` (uses *current_repo*)
> - `owner/repo#42` or `owner/repo/42`
> - `owner/repo 42`

Returns a dict with:

> - `repo`: `"owner/repo"` (or None if only a folder was given)
> - `number`: int
> - `kind`: `"issue"` | `"pr"` | `"discussion"` | None
> - `context_dir`: path to pre-prepared context (str or None)
> - `context_md`: path to the context markdown file (str or None)
> - `has_prepared_context`: bool — whether context files already exist
> - `source`: how the input was resolved (`"url"`, `"folder"`,
>   `"number"`, `"repo_number"`)
```pycon
>>> r = resolve_target('https://github.com/owner/repo/issues/42')
>>> r['repo'], r['number'], r['kind'], r['source']
('owner/repo', 42, 'issue', 'url')
```

```pycon
>>> r = resolve_target('#42', current_repo='owner/repo')
>>> r['repo'], r['number'], r['source']
('owner/repo', 42, 'number')
```

```pycon
>>> r = resolve_target('owner/repo#42')
>>> r['repo'], r['number'], r['source']
('owner/repo', 42, 'repo_number')
```

### ge.set_issue_status(repo, number, status, `*`, duplicate_of=None, statuses=('Backlog', 'Todo', 'In progress', 'In review', 'Done', 'Not planned', 'Duplicate'))

Set an issue’s status; GitHub closes or reopens it to match.

Returns `{'number', 'state', 'state_reason', 'status'}` as GitHub now
reports them. `Duplicate` needs `duplicate_of` (the original issue’s
number in the same repository). Raises `RuntimeError` when GitHub did not
apply it (issue statuses unavailable in that repository).

Setting an open status on a closed issue reopens it: check the state first
if that is not what you want.

```pycon
>>> # set_issue_status('owner/repo', 42, 'In progress')
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### ge.uninstall_skills(`*`, target_dir=None)

Remove ge skill symlinks from ~/.claude/skills/.

Only removes symlinks that point back into the ge package’s skill
directory.  Non-symlinks and symlinks owned by other packages are
left untouched.

* **Parameters:**
  **target_dir** – Directory to remove from.  Defaults to `~/.claude/skills/`.

### Modules

| [`qa`](_autosummary/ge.qa.html.md#module-ge.qa)                 | Q&A via GitHub Discussions: ask a collaborator a question, then act on the answer.      |
|----------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|
| [`analysis`](_autosummary/ge.analysis.html.md#module-ge.analysis)     | Issue and PR analysis: staleness, relevance, and state assessment.                      |
| [`batch`](_autosummary/ge.batch.html.md#module-ge.batch)           | File a batch of related issues: dependency order, cross-references, `blocked_by` edges. |
| [`context`](_autosummary/ge.context.html.md#module-ge.context)       | Context assembly and rendering.                                                         |
| [`github`](_autosummary/ge.github.html.md#module-ge.github)         | GitHub data fetching via gh CLI.                                                        |
| [`media`](_autosummary/ge.media.html.md#module-ge.media)           | Media download and video frame extraction.                                              |
| [`memory`](_autosummary/ge.memory.html.md#module-ge.memory)         | GitHub-backed durable memory for autonomous agent execution.                            |
| [`provenance`](_autosummary/ge.provenance.html.md#module-ge.provenance) | Post provenance: which identity an AI-authored GitHub post is signed as.                |
| [`run`](_autosummary/ge.run.html.md#module-ge.run)               | Autonomous-execution runner — Layer 3.                                                  |
| [`status`](_autosummary/ge.status.html.md#module-ge.status)         | GitHub's native issue statuses: read, set and search them.                              |
| [`util`](_autosummary/ge.util.html.md#module-ge.util)             | Internal utilities: gh CLI wrapper, subprocess helpers, URL parsing.                    |


# _autosummary/ge.qa.html.md

# ge.qa

Q&A via GitHub Discussions: ask a collaborator a question, then act on the answer.

An agent that needs a person’s decision asks it as a **Discussion in an answerable
category** (`Q&A` by default), **one Discussion per question**, mentioning whoever
should answer. The Q&A category gives each question a machine-readable lifecycle,
which a single container thread with one comment per question would not:

| Status       | Meaning                                                                                                                       |
|--------------|-------------------------------------------------------------------------------------------------------------------------------|
| `unanswered` | open, and nothing answers it: no marked answer, and no<br/>accepted reply that the asker has not replied to since             |
| `answered`   | open, and an answer exists: act on it, [`close()`](_autosummary/ge.qa.html.md#ge.qa.close) it,<br/>then say what you did |
| `closed`     | closed (resolved, outdated or duplicate)                                                                                      |

An answer is the comment marked as the answer (`source='chosen'`) or, failing
that, the latest reply that `accept_reply` accepts (`source='reply'`), threaded
replies included, as long as the asker has not commented after it. So an answer
that asks something back is `answered`; once the asker replies, the question is
`unanswered` again until the person answers that. The default,
[`collaborator_reply()`](_autosummary/ge.qa.html.md#ge.qa.collaborator_reply), accepts a reply from an owner, member or collaborator of
the repository who is not the asker; pass your own predicate to accept, say, only
replies from the person the question was for. When the asker and the answerer post
from the same account, no reply passes the default: mark the answer.

Everything goes through the `gh` CLI (GraphQL: Discussions have no REST API).

```pycon
>>> q = {'author': {'login': 'bot'}, 'answer': None, 'closed': False,
...      'comments': {'nodes': [
...          {'author': {'login': 'bot'}, 'authorAssociation': 'OWNER', 'body': 'ping'},
...          {'author': {'login': 'ana'}, 'authorAssociation': 'MEMBER', 'body': 'Use B.'},
...      ]}}
>>> find_answer(q)['body']
'Use B.'
>>> question_status(q)
'answered'
>>> mention_line(['@ana', 'bo'])
'For @ana, @bo:'
```

### Module Attributes

| [`DEFAULT_CATEGORY`](_autosummary/ge.qa.html.md#ge.qa.DEFAULT_CATEGORY)       | The Discussion category questions go to.                                                                            |
|-------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------|
| [`TRUSTED_ASSOCIATIONS`](_autosummary/ge.qa.html.md#ge.qa.TRUSTED_ASSOCIATIONS)   | Author associations whose replies count as answers by default.                                                      |
| [`DEFAULT_COMMENT_WINDOW`](_autosummary/ge.qa.html.md#ge.qa.DEFAULT_COMMENT_WINDOW) | How many of a question's latest top-level comments are read to look for a reply.                                    |
| [`DEFAULT_REPLY_WINDOW`](_autosummary/ge.qa.html.md#ge.qa.DEFAULT_REPLY_WINDOW)   | How many of each comment's latest threaded replies are read.                                                        |
| [`DEFAULT_LIMIT`](_autosummary/ge.qa.html.md#ge.qa.DEFAULT_LIMIT)          | How many questions a listing returns at most (after its status filter).                                             |
| [`CLOSE_REASONS`](_autosummary/ge.qa.html.md#ge.qa.CLOSE_REASONS)          | GitHub's `DiscussionCloseReason` values.                                                                            |
| [`QUESTION_STATUSES`](_autosummary/ge.qa.html.md#ge.qa.QUESTION_STATUSES)      | What [`questions()`](_autosummary/ge.qa.html.md#ge.qa.questions) reports for each question (see the module table). |
| [`AcceptReply`](_autosummary/ge.qa.html.md#ge.qa.AcceptReply)            | does this reply answer the question?                                                                                |

### Functions

| [`answer`](_autosummary/ge.qa.html.md#ge.qa.answer)(repo, number, \*\*kwargs)                  | The answer to question *number*, or `None` while there is none.                                                                                                                                |
|----------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`answered`](_autosummary/ge.qa.html.md#ge.qa.answered)(repo, \*\*kwargs)                        | Open questions that have an answer: act on each, [`close()`](_autosummary/ge.qa.html.md#ge.qa.close) it, then say what you did (closing first means a crash in between never acts twice). |
| [`ask`](_autosummary/ge.qa.html.md#ge.qa.ask)(repo, title, body, \*[, mention, ...])        | Open one Discussion for one question; return its `id`, `number`, `url`, `title` and `reused`.                                                                                                  |
| [`close`](_autosummary/ge.qa.html.md#ge.qa.close)(repo, number, \*[, reason, provenance])     | Close question *number* (`RESOLVED`, `OUTDATED` or `DUPLICATE`).                                                                                                                               |
| [`collaborator_reply`](_autosummary/ge.qa.html.md#ge.qa.collaborator_reply)(comment, question)             | Default `accept_reply`: a reply by an owner, member or collaborator who is not the asker.                                                                                                      |
| [`find_answer`](_autosummary/ge.qa.html.md#ge.qa.find_answer)(question, \*[, accept_reply])         | The answer to a raw question node, or `None` while there is none.                                                                                                                              |
| [`mention_line`](_autosummary/ge.qa.html.md#ge.qa.mention_line)(logins)                              | The line that names whoever should answer (`@` added where missing).                                                                                                                           |
| [`question`](_autosummary/ge.qa.html.md#ge.qa.question)(repo, number, \*[, comment_window, ...]) | One question by number, with its `status` and `answer`.                                                                                                                                        |
| [`question_body`](_autosummary/ge.qa.html.md#ge.qa.question_body)(body, \*[, mention])                | The posted body: the mention line first, so the answerer sees it is theirs.                                                                                                                    |
| [`question_category`](_autosummary/ge.qa.html.md#ge.qa.question_category)(repo, \*[, category])           | The repository id and the answerable category questions go to.                                                                                                                                 |
| [`question_status`](_autosummary/ge.qa.html.md#ge.qa.question_status)(question, \*[, accept_reply])     | `closed`, `answered` or `unanswered` (see the module table).                                                                                                                                   |
| [`questions`](_autosummary/ge.qa.html.md#ge.qa.questions)(repo, \*[, category, status, ...])      | The category's questions, newest first, each with its `status` and `answer`.                                                                                                                   |
| [`replies_from`](_autosummary/ge.qa.html.md#ge.qa.replies_from)(\*logins)                            | An `accept_reply` that accepts replies only from these people.                                                                                                                                 |
| [`thread`](_autosummary/ge.qa.html.md#ge.qa.thread)(question)                                  | A raw question's comments and their threaded replies, oldest first.                                                                                                                            |
| [`unanswered`](_autosummary/ge.qa.html.md#ge.qa.unanswered)(repo, \*\*kwargs)                      | Open questions nothing answers yet (keywords as [`questions()`](_autosummary/ge.qa.html.md#ge.qa.questions)).                                                                                 |

### ge.qa.AcceptReply

does this reply answer the question?

* **Type:**
  `accept_reply(comment, question) -> bool`

alias of `Callable`[[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict), [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)], [`bool`](https://docs.python.org/3/builtins/functions.html#bool)]

### ge.qa.CLOSE_REASONS *= ('RESOLVED', 'OUTDATED', 'DUPLICATE')*

GitHub’s `DiscussionCloseReason` values.

### ge.qa.DEFAULT_CATEGORY *= 'Q&A'*

The Discussion category questions go to. It must be *answerable* (GitHub’s
“Question / Answer” format), which is what gives a question its answer slot.

### ge.qa.DEFAULT_COMMENT_WINDOW *= 20*

How many of a question’s latest top-level comments are read to look for a reply.

### ge.qa.DEFAULT_LIMIT *= 50*

How many questions a listing returns at most (after its status filter).

### ge.qa.DEFAULT_REPLY_WINDOW *= 10*

How many of each comment’s latest threaded replies are read.

### ge.qa.QUESTION_STATUSES *= ('unanswered', 'answered', 'closed')*

What [`questions()`](_autosummary/ge.qa.html.md#ge.qa.questions) reports for each question (see the module table).

### ge.qa.TRUSTED_ASSOCIATIONS *= frozenset({'COLLABORATOR', 'MEMBER', 'OWNER'})*

Author associations whose replies count as answers by default.

### ge.qa.answer(repo, number, \*\*kwargs)

The answer to question *number*, or `None` while there is none.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.qa.answered(repo, \*\*kwargs)

Open questions that have an answer: act on each, [`close()`](_autosummary/ge.qa.html.md#ge.qa.close) it, then say
what you did (closing first means a crash in between never acts twice).

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/typing.html#typing.Iterator)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.qa.ask(repo, title, body, `*`, mention=(), category='Q&A', title_prefix='', reuse=True, provenance=None)

Open one Discussion for one question; return its `id`, `number`, `url`,
`title` and `reused`.

With `reuse` (the default), an open question in the category with the same
title is returned instead of asking again, so an agent that retries after a
crash does not post the question twice. `provenance` overrides the
`GE_POST_PROVENANCE` setting for this post.

```pycon
>>> # ask('owner/repo', 'Squash or rebase for v2?', 'Context...', mention=['ana'])
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### ge.qa.close(repo, number, `*`, reason='RESOLVED', provenance=None)

Close question *number* (`RESOLVED`, `OUTDATED` or `DUPLICATE`).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### ge.qa.collaborator_reply(comment, question)

Default `accept_reply`: a reply by an owner, member or collaborator who is
not the asker. For a signed question the asker is the agent’s signed posts,
whatever the account, so the operator’s own plain reply counts.

```pycon
>>> q = {'author': {'login': 'bot'}}
>>> collaborator_reply({'author': {'login': 'ana'}, 'authorAssociation': 'MEMBER'}, q)
True
>>> collaborator_reply({'author': {'login': 'bot'}, 'authorAssociation': 'OWNER'}, q)
False
>>> collaborator_reply({'author': {'login': 'zed'}, 'authorAssociation': 'NONE'}, q)
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### ge.qa.find_answer(question, \*, accept_reply=<function collaborator_reply>)

The answer to a raw question node, or `None` while there is none.

The marked answer wins. Otherwise the latest reply `accept_reply` accepts,
unless the asker has commented after it (the ball is back with the answerer).

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.qa.mention_line(logins)

The line that names whoever should answer (`@` added where missing).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.qa.question(repo, number, \*, comment_window=20, reply_window=10, accept_reply=<function collaborator_reply>)

One question by number, with its `status` and `answer`.

Raises `LookupError` ([`ge.util.GraphQLNotFound`](_autosummary/ge.util.html.md#ge.util.GraphQLNotFound)) when there is no
such repository or discussion.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### ge.qa.question_body(body, `*`, mention=())

The posted body: the mention line first, so the answerer sees it is theirs.

```pycon
>>> question_body('Squash or rebase?', mention=['ana'])
'For @ana:\n\nSquash or rebase?'
>>> question_body('Squash or rebase?')
'Squash or rebase?'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.qa.question_category(repo, `*`, category='Q&A')

The repository id and the answerable category questions go to.

Raises `ValueError` naming the categories that exist when *category* is
missing or not answerable (Discussions off, or no Q&A-format category).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### ge.qa.question_status(question, \*, accept_reply=<function collaborator_reply>)

`closed`, `answered` or `unanswered` (see the module table).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.qa.questions(repo, \*, category='Q&A', status=None, include_closed=False, limit=50, comment_window=20, reply_window=10, accept_reply=<function collaborator_reply>)

The category’s questions, newest first, each with its `status` and `answer`.

`status` (`unanswered`, `answered` or `closed`) keeps only those, and
`limit` counts what is returned, not what is scanned. Closed questions are
read only with `include_closed` (or `status='closed'`).

```pycon
>>> # for q in questions('owner/repo'): print(q['status'], q['title'])
```

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/typing.html#typing.Iterator)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.qa.replies_from(\*logins)

An `accept_reply` that accepts replies only from these people.

```pycon
>>> accept = replies_from('@ana')
>>> accept({'author': {'login': 'ana'}}, {'author': {'login': 'bot'}})
True
>>> accept({'author': {'login': 'bo'}}, {'author': {'login': 'bot'}})
False
>>> replies_from('@')({'author': None}, {'author': {'login': 'bot'}})
False
```

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/typing.html#typing.Callable)[[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict), [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)], [`bool`](https://docs.python.org/3/builtins/functions.html#bool)]

### ge.qa.thread(question)

A raw question’s comments and their threaded replies, oldest first.

```pycon
>>> q = {'comments': {'nodes': [
...     {'createdAt': '1', 'body': 'a', 'replies': {'nodes': [{'createdAt': '3', 'body': 'c'}]}},
...     {'createdAt': '2', 'body': 'b'}]}}
>>> [c['body'] for c in thread(q)]
['a', 'b', 'c']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.qa.unanswered(repo, \*\*kwargs)

Open questions nothing answers yet (keywords as [`questions()`](_autosummary/ge.qa.html.md#ge.qa.questions)).

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/typing.html#typing.Iterator)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]


# _autosummary/ge.analysis.html.md

# ge.analysis

Issue and PR analysis: staleness, relevance, and state assessment.

Examines an issue or PR to determine if it’s still relevant, already fixed,
or needs further investigation before work begins.

### Module Attributes

| [`STALE_CLAIM_DAYS`](_autosummary/ge.analysis.html.md#ge.analysis.STALE_CLAIM_DAYS)   | Days without activity after which an In progress / In review issue is flagged.   |
|---------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`ICEBOX_LABEL`](_autosummary/ge.analysis.html.md#ge.analysis.ICEBOX_LABEL)       | The label that marks an open issue as put off on purpose (someday/maybe).        |

### Functions

| [`analyze_issue`](_autosummary/ge.analysis.html.md#ge.analysis.analyze_issue)(repo, number, \*[, ...])       | Analyze an issue for staleness and current relevance.                   |
|-----------------------------------------------------------------------------------------------|-------------------------------------------------------------------------|
| [`analyze_pr`](_autosummary/ge.analysis.html.md#ge.analysis.analyze_pr)(repo, number)                     | Analyze a PR for review context and merge readiness.                    |
| [`check_referenced_files`](_autosummary/ge.analysis.html.md#ge.analysis.check_referenced_files)(repo, file_paths, \*) | Check if files mentioned in an issue still exist on the default branch. |

### ge.analysis.ICEBOX_LABEL *= 'icebox'*

The label that marks an open issue as put off on purpose (someday/maybe).

### ge.analysis.STALE_CLAIM_DAYS *= 14*

Days without activity after which an In progress / In review issue is flagged.

### ge.analysis.analyze_issue(repo, number, `*`, stale_claim_days=14)

Analyze an issue for staleness and current relevance.

Returns a dict with:

> - state: open/closed
> - state_reason: completed / not_planned / duplicate / reopened, or None
> - status: GitHub’s native status (Backlog, Todo, In progress, …), or None
> - age_days: days since creation
> - last_activity_days: days since last comment/event
> - labels: list of label names
> - related_prs: PRs that reference this issue
> - related_commits: commits mentioning this issue
> - referenced_files: files mentioned in the issue body
> - signals: list of human-readable observations about freshness
> - recommendation: ‘proceed’, ‘investigate’, ‘iceboxed’ or ‘likely_resolved’

An open issue labelled `icebox` ([`ICEBOX_LABEL`](_autosummary/ge.analysis.html.md#ge.analysis.ICEBOX_LABEL)) was put off on purpose:
kept open, out of the lists until a revisit date. Its recommendation is
`iceboxed`, so a worker asks before taking it up.

```pycon
>>> # analysis = analyze_issue('owner/repo', 42)
```

### ge.analysis.analyze_pr(repo, number)

Analyze a PR for review context and merge readiness.

Returns a dict with state, review status, CI signals, conflicts, etc.

```pycon
>>> # analysis = analyze_pr('owner/repo', 7)
```

### ge.analysis.check_referenced_files(repo, file_paths, `*`, ref=None)

Check if files mentioned in an issue still exist on the default branch.

Returns dict mapping path -> {‘exists’: bool, ‘snippet’: str | None}.

```pycon
>>> # status = check_referenced_files('owner/repo', ['src/main.py'])
```


# _autosummary/ge.batch.html.md

# ge.batch

File a batch of related issues: dependency order, cross-references, `blocked_by` edges.

A batch is a list of records, each with a `key` local to the batch:

```default
[
  {"key": "A", "title": "Parser", "body": "First piece."},
  {"key": "B", "title": "Printer", "body": "Uses the parser of {#A}.",
   "labels": ["enhancement"], "depends_on": ["A", "#12"]}
]
```

[`file_issues()`](_autosummary/ge.batch.html.md#ge.batch.file_issues) validates the whole batch before filing anything (field
types, unique keys, known references, no dependency cycle), then:

1. creates the issues in dependency order, replacing each `{#KEY}` in a body
   with the `#number` that issue became (write `{{#x}}` for a literal `{#x}`);
2. updates every body whose final text differs from what was last sent: the
   ones that referred to a key filed later, and any record edited since. A body
   someone has edited on GitHub since is never overwritten: it is listed in
   `body_conflicts` instead (`force=True` overwrites);
3. creates a GitHub `blocked_by` dependency edge for every `depends_on`
   that the blocked issue does not already have. GitHub only accepts issues as
   blockers: a `depends_on` that names a pull request is skipped and reported in
   `pr_dependencies` (it is not an error).

`depends_on` takes batch keys and existing issues (`12`, `"#12"`,
`"owner/repo#12"`). Progress is written to a map file after every step, so
an interrupted run is resumed by running it again. Each body carries a hidden
marker for its record (its key and the batch name), so an issue created just
before a crash (or after a lost map) is found among the repository’s recent
issues and adopted, not filed twice.
The map’s shape is stable, for writing the links back into a source document:

```default
{"repo": "owner/repo",
 "issues": {"A": {"number": 7, "url": "...", "id": 123, "body_sha": "..."}},
 "edges": [{"blocked": "B", "blocker": "A"}],
 "edge_errors": [{"blocked": "B", "blocker": "#12", "error": "..."}],
 "pr_dependencies": [{"blocked": "B", "blocker": "#13", "url": "..."}],
 "body_conflicts": ["C"]}
```

The batch knows nothing about any document format: produce the records however you like.

### Module Attributes

| [`REF_PATTERN`](_autosummary/ge.batch.html.md#ge.batch.REF_PATTERN)    | `{#KEY}` in a body becomes `#number` once KEY is filed; `{{#KEY}}` stays literal.   |
|-----------------------------------------------------------------|-------------------------------------------------------------------------------------|
| [`EXISTING_ISSUE`](_autosummary/ge.batch.html.md#ge.batch.EXISTING_ISSUE) | `12`, `#12`, `owner/repo#12`.                                                       |
| [`DEFAULT_PAUSE`](_autosummary/ge.batch.html.md#ge.batch.DEFAULT_PAUSE)  | Seconds after each write to GitHub; it throttles bursts of content creation.        |
| [`ADOPT_PAGES`](_autosummary/ge.batch.html.md#ge.batch.ADOPT_PAGES)    | Pages of 100 of the repository's most recent issues searched for an unrecorded one. |

### Functions

| [`file_issues`](_autosummary/ge.batch.html.md#ge.batch.file_issues)(records, repo, \*[, map_path, ...])   | File *records* as issues in *repo* (`owner/name` or URL); return the map (see module doc).   |
|----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------|
| [`load_records`](_autosummary/ge.batch.html.md#ge.batch.load_records)(path)                                | Records from a `.json` file (a list), or `.yaml` / `.yml` when PyYAML is installed.          |
| [`marker`](_autosummary/ge.batch.html.md#ge.batch.marker)(record[, batch])                           | Hidden line identifying the record an issue was filed from.                                  |
| [`render_body`](_autosummary/ge.batch.html.md#ge.batch.render_body)(body, numbers)                        | Replace `{#KEY}` with `#number` for every key already filed.                                 |
| [`validate`](_autosummary/ge.batch.html.md#ge.batch.validate)(records)                                 | Check a batch and return its keys in filing order; raise ValueError on any problem.          |

### ge.batch.ADOPT_PAGES *= 3*

Pages of 100 of the repository’s most recent issues searched for an unrecorded one.

### ge.batch.DEFAULT_PAUSE *= 1.0*

Seconds after each write to GitHub; it throttles bursts of content creation.

### ge.batch.EXISTING_ISSUE *= re.compile('^(?:(?P<repo>[\\\\w.-]+/[\\\\w.-]+))?#?(?P<number>\\\\d+)$')*

`12`, `#12`, `owner/repo#12`.

* **Type:**
  An existing issue named in `depends_on`

### ge.batch.REF_PATTERN *= re.compile('(?<!\\\\{)\\\\{#([^{}\\\\s]+)\\\\}(?!\\\\})')*

`{#KEY}` in a body becomes `#number` once KEY is filed; `{{#KEY}}` stays literal.

### ge.batch.file_issues(records, repo, \*, map_path=None, batch=None, force=False, api=None, pause=1.0, adopt_pages=3, sleep=<built-in function sleep>, log=<built-in function print>)

File *records* as issues in *repo* (`owner/name` or URL); return the map (see module doc).

*api* defaults to [`ge.util.gh_api()`](_autosummary/ge.util.html.md#ge.util.gh_api); pass a fake to test.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### ge.batch.load_records(path)

Records from a `.json` file (a list), or `.yaml` / `.yml` when PyYAML is installed.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.batch.marker(record, batch=None)

Hidden line identifying the record an issue was filed from.

It hashes the key and the *batch* name, so two batches using the same keys
in one repository never adopt each other’s issues; without a batch name the
title stands in for it.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.batch.render_body(body, numbers)

Replace `{#KEY}` with `#number` for every key already filed.

```pycon
>>> render_body("after {#A}, before {#B}, literal {{#A}}", {"A": 7})
'after #7, before {#B}, literal {#A}'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.batch.validate(records)

Check a batch and return its keys in filing order; raise ValueError on any problem.

```pycon
>>> validate([{"key": "B", "title": "b", "depends_on": ["A"]},
...           {"key": "A", "title": "a", "body": "see {#B}"}])
['A', 'B']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]


# _autosummary/ge.context.html.md

# ge.context

Context assembly and rendering.

Combines issue/PR data, comments, media, and analysis into a single
structured context document that an AI agent can consume.

### Functions

| [`prepare_discussion`](_autosummary/ge.context.html.md#ge.context.prepare_discussion)(repo, number, \*[, ...])        | Prepare full context for a GitHub Discussion.                 |
|-----------------------------------------------------------------------------------------------------|---------------------------------------------------------------|
| [`prepare_issue`](_autosummary/ge.context.html.md#ge.context.prepare_issue)(repo, number, \*[, output_dir, ...]) | Prepare full context for working on a GitHub issue.           |
| [`prepare_pr`](_autosummary/ge.context.html.md#ge.context.prepare_pr)(repo, number, \*[, output_dir, ...])    | Prepare full context for working on or reviewing a GitHub PR. |
| [`render_discussion_context`](_autosummary/ge.context.html.md#ge.context.render_discussion_context)(ctx)                     | Render discussion context as a structured markdown document.  |
| [`render_issue_context`](_autosummary/ge.context.html.md#ge.context.render_issue_context)(ctx)                          | Render issue context as a structured markdown document.       |
| [`render_pr_context`](_autosummary/ge.context.html.md#ge.context.render_pr_context)(ctx)                             | Render PR context as a structured markdown document.          |

### ge.context.prepare_discussion(repo, number, `*`, output_dir=None, download_media_flag=True, describe_media=True)

Prepare full context for a GitHub Discussion.

Fetches the discussion and its comments via GraphQL, downloads media,
and writes a context document.

```pycon
>>> # ctx = prepare_discussion('owner/repo', 5)
```

### ge.context.prepare_issue(repo, number, `*`, output_dir=None, download_media_flag=True, describe_media=True)

Prepare full context for working on a GitHub issue.

Fetches the issue, comments, media, and performs staleness analysis.
Writes a context document and manifest to output_dir.

When `describe_media` is True (default) and the `anthropic` package
is installed with `ANTHROPIC_API_KEY` set, downloaded images are sent
to the Claude API for automated description.  The description is included
in the context document so the agent has visual context without manual
image pasting.

Returns dict with all assembled context.

```pycon
>>> # ctx = prepare_issue('owner/repo', 42)
```

### ge.context.prepare_pr(repo, number, `*`, output_dir=None, download_media_flag=True, include_diff=True, describe_media=True)

Prepare full context for working on or reviewing a GitHub PR.

```pycon
>>> # ctx = prepare_pr('owner/repo', 7)
```

### ge.context.render_discussion_context(ctx)

Render discussion context as a structured markdown document.

### ge.context.render_issue_context(ctx)

Render issue context as a structured markdown document.

### ge.context.render_pr_context(ctx)

Render PR context as a structured markdown document.


# _autosummary/ge.github.html.md

# ge.github

GitHub data fetching via gh CLI.

Provides functions to retrieve issues, PRs, comments, timeline events,
related commits, and referenced code – all through the gh CLI so that
private repo access is handled by the user’s existing gh auth.

### Functions

| [`find_related_commits`](_autosummary/ge.github.html.md#ge.github.find_related_commits)(repo, issue_number, \*)   | Find recent commits that reference this issue number.                                                                                   |
|-------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| [`find_related_prs`](_autosummary/ge.github.html.md#ge.github.find_related_prs)(repo, issue_number)           | Find PRs that reference or close this issue.                                                                                            |
| [`get_comments`](_autosummary/ge.github.html.md#ge.github.get_comments)(repo, number)                     | Fetch all comments on an issue or PR.                                                                                                   |
| [`get_commit_status`](_autosummary/ge.github.html.md#ge.github.get_commit_status)(repo, ref)                   | Fetch the combined commit status (CI checks) for a git ref.                                                                             |
| [`get_default_branch`](_autosummary/ge.github.html.md#ge.github.get_default_branch)(repo)                       | Get the default branch name for a repo.                                                                                                 |
| [`get_discussion`](_autosummary/ge.github.html.md#ge.github.get_discussion)(repo, number)                   | Fetch a GitHub Discussion via GraphQL (discussions aren't in REST API).                                                                 |
| [`get_file_at_ref`](_autosummary/ge.github.html.md#ge.github.get_file_at_ref)(repo, path, \*[, ref])         | Fetch a file's content at a specific git ref (branch, tag, sha).                                                                        |
| [`get_issue`](_autosummary/ge.github.html.md#ge.github.get_issue)(repo, number)                        | Fetch a GitHub issue with body, labels, assignees, state, etc.                                                                          |
| [`get_pr`](_autosummary/ge.github.html.md#ge.github.get_pr)(repo, number)                           | Fetch a GitHub pull request with body, diff stats, merge state, etc.                                                                    |
| [`get_pr_diff`](_autosummary/ge.github.html.md#ge.github.get_pr_diff)(repo, number)                      | Fetch the raw diff of a PR.                                                                                                             |
| [`get_pr_files`](_autosummary/ge.github.html.md#ge.github.get_pr_files)(repo, number)                     | Fetch the list of files changed in a PR.                                                                                                |
| [`get_review_comments`](_autosummary/ge.github.html.md#ge.github.get_review_comments)(repo, number)              | Fetch inline review comments on a PR (code-level comments).                                                                             |
| [`get_reviews`](_autosummary/ge.github.html.md#ge.github.get_reviews)(repo, number)                      | Fetch PR reviews (approved, changes requested, etc.).                                                                                   |
| [`get_timeline`](_autosummary/ge.github.html.md#ge.github.get_timeline)(repo, number)                     | Fetch the issue/PR timeline (events: referenced, closed, labeled, ...).                                                                 |
| [`mentions_issue`](_autosummary/ge.github.html.md#ge.github.mentions_issue)(text, number)                   | Whether *text* references issue *number* as `#number` (GitHub search ignores the `#`, so a search for it also matches the bare number). |

### ge.github.find_related_commits(repo, issue_number, `*`, limit=20)

Find recent commits that reference this issue number.

```pycon
>>> # commits = find_related_commits('owner/repo', 42)
```

### ge.github.find_related_prs(repo, issue_number)

Find PRs that reference or close this issue.

Uses the timeline API to find cross-referenced PRs, and also searches
for PRs mentioning the issue number.

```pycon
>>> # prs = find_related_prs('owner/repo', 42)
```

### ge.github.get_comments(repo, number)

Fetch all comments on an issue or PR.

```pycon
>>> # comments = get_comments('owner/repo', 42)
```

### ge.github.get_commit_status(repo, ref)

Fetch the combined commit status (CI checks) for a git ref.

```pycon
>>> # status = get_commit_status('owner/repo', 'abc123')
```

### ge.github.get_default_branch(repo)

Get the default branch name for a repo.

```pycon
>>> # branch = get_default_branch('owner/repo')
```

### ge.github.get_discussion(repo, number)

Fetch a GitHub Discussion via GraphQL (discussions aren’t in REST API).

```pycon
>>> # disc = get_discussion('owner/repo', 5)
```

### ge.github.get_file_at_ref(repo, path, `*`, ref='HEAD')

Fetch a file’s content at a specific git ref (branch, tag, sha).

```pycon
>>> # content = get_file_at_ref('owner/repo', 'src/main.py', ref='main')
```

### ge.github.get_issue(repo, number)

Fetch a GitHub issue with body, labels, assignees, state, etc.

```pycon
>>> # issue = get_issue('owner/repo', 42)
```

### ge.github.get_pr(repo, number)

Fetch a GitHub pull request with body, diff stats, merge state, etc.

```pycon
>>> # pr = get_pr('owner/repo', 7)
```

### ge.github.get_pr_diff(repo, number)

Fetch the raw diff of a PR.

```pycon
>>> # diff = get_pr_diff('owner/repo', 7)
```

### ge.github.get_pr_files(repo, number)

Fetch the list of files changed in a PR.

```pycon
>>> # files = get_pr_files('owner/repo', 7)
```

### ge.github.get_review_comments(repo, number)

Fetch inline review comments on a PR (code-level comments).

```pycon
>>> # review_comments = get_review_comments('owner/repo', 7)
```

### ge.github.get_reviews(repo, number)

Fetch PR reviews (approved, changes requested, etc.).

```pycon
>>> # reviews = get_reviews('owner/repo', 7)
```

### ge.github.get_timeline(repo, number)

Fetch the issue/PR timeline (events: referenced, closed, labeled, …).

This gives us cross-references, commits that mention the issue, etc.

```pycon
>>> # events = get_timeline('owner/repo', 42)
```

### ge.github.mentions_issue(text, number)

Whether *text* references issue *number* as `#number` (GitHub search
ignores the `#`, so a search for it also matches the bare number).

```pycon
>>> mentions_issue('Fixes #12.', 12), mentions_issue('see #123', 12), mentions_issue('v12', 12)
(True, False, False)
>>> mentions_issue('closes owner/repo#12', 12)
True
```


# _autosummary/ge.media.html.md

# ge.media

Media download and video frame extraction.

Downloads images and videos from GitHub issues/PRs, handling private repo
auth via gh token. Extracts representative frames from videos using ffmpeg.
Provides AI-powered image description and clipboard montage utilities.

### Functions

| [`copy_images_to_clipboard`](_autosummary/ge.media.html.md#ge.media.copy_images_to_clipboard)(\*image_paths[, ...])   | Create a montage of images and copy it to the macOS clipboard.       |
|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`describe_images`](_autosummary/ge.media.html.md#ge.media.describe_images)(\*image_paths[, prompt, ...])    | Use the Claude API to describe images, returning a text description. |
| [`download_media`](_autosummary/ge.media.html.md#ge.media.download_media)(markdown[, output_dir, ...])      | Download all media referenced in markdown to a local directory.      |
| [`extract_video_frames`](_autosummary/ge.media.html.md#ge.media.extract_video_frames)(video_path, \*[, ...])      | Extract representative frames from a video file using ffmpeg.        |
| [`process_all_media`](_autosummary/ge.media.html.md#ge.media.process_all_media)(markdown[, output_dir])        | Download all media and extract video frames.                         |

### ge.media.copy_images_to_clipboard(\*image_paths, tile='3x', geometry='800x600+10+10', montage_path=None)

Create a montage of images and copy it to the macOS clipboard.

Combines multiple images into a single grid image using ImageMagick,
then copies it to the clipboard via `osascript` so the user can
paste it into Claude Code with Cmd+V.

* **Parameters:**
  * **\*image_paths** – Paths to image files to combine.
  * **tile** – Montage tile layout (e.g. ‘3x’ for 3 columns).
  * **geometry** – Tile geometry (size+padding).
  * **montage_path** – Where to save the montage file. Defaults to
    `/tmp/ge_montage.png`.
* **Returns:**
  Path to the montage file.
* **Return type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

```pycon
>>> # path = copy_images_to_clipboard('img1.png', 'img2.png')
```

### ge.media.describe_images(\*image_paths, prompt='Describe what you see in these images in detail. If they appear to be screenshots of a bug or UI issue, describe the problem visible.', model='claude-sonnet-4-5-20250514', max_tokens=4096)

Use the Claude API to describe images, returning a text description.

Requires the `anthropic` package and a valid `ANTHROPIC_API_KEY`.

* **Parameters:**
  * **\*image_paths** – One or more paths to image files.
  * **prompt** – The text prompt sent alongside the images.
  * **model** – Claude model to use for vision analysis.
  * **max_tokens** – Maximum tokens in the response.
* **Returns:**
  The model’s textual description of the images.
* **Return type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

```pycon
>>> # description = describe_images('screenshot.png', 'error.jpg')
```

### ge.media.download_media(markdown, output_dir=None, `*`, download_images=True, download_videos=True)

Download all media referenced in markdown to a local directory.

Returns a dict with:

> - url_map: {original_url: local_path} for successful downloads
> - manifest: list of dicts with url, local_path, kind, alt, status
> - rewritten_markdown: markdown with URLs replaced by local paths
```pycon
>>> # result = download_media('![img](https://example.com/a.png)', '/tmp/media')
```

### ge.media.extract_video_frames(video_path, `*`, n_frames=5, output_dir=None, mode='scene', scene_threshold=0.3)

Extract representative frames from a video file using ffmpeg.

Two modes are available:

- `mode='scene'` (default): Uses ffmpeg’s scene change detection filter
  to extract frames where visual content actually changes. Better for bug
  reproduction videos where you want one frame per distinct UI state.
  `scene_threshold` controls sensitivity (0.0–1.0, lower = more frames).
  Falls back to ‘uniform’ if scene detection yields no frames.
- `mode='uniform'`: Extracts `n_frames` evenly-spaced frames.

Returns list of paths to extracted frame images (JPEG).

```pycon
>>> # frames = extract_video_frames('demo.mp4')
>>> # frames = extract_video_frames('demo.mp4', mode='uniform', n_frames=5)
```

### ge.media.process_all_media(markdown, output_dir=None)

Download all media and extract video frames.

Returns a dict with:

> - url_map, manifest, rewritten_markdown (from download_media)
> - video_frames: {video_local_path: [frame_paths]}
> - images: list of local image paths (for user to paste into agent)
> - all_visual_files: combined list of images + video frames
```pycon
>>> # result = process_all_media(issue_body)
```


# _autosummary/ge.memory.html.md

# ge.memory

GitHub-backed durable memory for autonomous agent execution.

Three stores exposed as `collections.abc` facades. GitHub is the single
source of truth; a thin per-store local snapshot under `.ge/cache/` is a
hydrate-only cache (disposable, never authoritative).

- [`RoadmapStore`](_autosummary/ge.memory.html.md#ge.memory.RoadmapStore) — `MutableMapping[task_id, TaskRecord]` over a
  *roadmap issue* whose body holds a markdown task list between
  `<!-- ge:roadmap:begin -->` / `<!-- ge:roadmap:end -->` markers.
- [`DecisionLog`](_autosummary/ge.memory.html.md#ge.memory.DecisionLog) — append-only `Iterable[Decision]` backed by
  decision-tagged comments on an issue or PR.
- [`TriageBacklog`](_autosummary/ge.memory.html.md#ge.memory.TriageBacklog) — `MutableMapping[issue_ref, TriageVerdict]`
  spanning multiple repos. Backed by a tracking issue containing a fenced
  JSON block (`<!-- ge:triage:begin -->` / `end`). Cross-repo refs use
  `"owner/repo#N"`.

The [`github_memory()`](_autosummary/ge.memory.html.md#ge.memory.github_memory) factory bundles these into a mall.

## Design notes

- Writes go to GitHub *first*; the local cache is updated as a side-effect on
  successful round-trip. A failed write does **not** poison the cache.
- `check_requirements` verifies `gh` is installed, authenticated, and
  carries the `project` scope (needed if the user later switches the
  triage backend to a GitHub Project).

### Functions

| [`github_memory`](_autosummary/ge.memory.html.md#ge.memory.github_memory)(repo, \*[, roadmap_issue, ...])   | Bundle the three stores into a "mall" dict keyed by name.   |
|--------------------------------------------------------------------------------------------------|-------------------------------------------------------------|
| [`check_requirements`](_autosummary/ge.memory.html.md#ge.memory.check_requirements)(\*[, require_project_scope]) | Verify external prerequisites for the memory layer.         |

### Classes

| [`TaskState`](_autosummary/ge.memory.html.md#ge.memory.TaskState)(\*values)                               | Roadmap task lifecycle state.                                                              |
|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------|
| [`TaskRecord`](_autosummary/ge.memory.html.md#ge.memory.TaskRecord)(id, title[, state, metadata])          | A single roadmap task.                                                                     |
| [`TriageVerdict`](_autosummary/ge.memory.html.md#ge.memory.TriageVerdict)(\*values)                           | Triage classification for an issue.                                                        |
| [`TriageEntry`](_autosummary/ge.memory.html.md#ge.memory.TriageEntry)(ref, verdict[, order, ...])           | A cross-repo triage backlog entry.                                                         |
| [`Decision`](_autosummary/ge.memory.html.md#ge.memory.Decision)(summary[, rationale, metadata, ...])     | A logged decision (rendered as a tagged comment on an issue/PR).                           |
| [`RoadmapStore`](_autosummary/ge.memory.html.md#ge.memory.RoadmapStore)(repo, issue_number, \*[, cache_dir]) | A `MutableMapping[task_id, TaskRecord]` over a roadmap issue.                              |
| [`DecisionLog`](_autosummary/ge.memory.html.md#ge.memory.DecisionLog)(repo, target_number, \*[, ...])       | Append-only iterable of [`Decision`](_autosummary/ge.memory.html.md#ge.memory.Decision) records. |
| [`TriageBacklog`](_autosummary/ge.memory.html.md#ge.memory.TriageBacklog)(repo, tracking_issue, \*[, ...])    | Cross-repo triage backlog.                                                                 |

### *class* ge.memory.Decision(summary, rationale='', metadata=dict(), created_at=None, url=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A logged decision (rendered as a tagged comment on an issue/PR).

### *class* ge.memory.DecisionLog(repo, target_number, `*`, cache_dir=None, provenance=None)

Bases: [`Iterable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Iterable)

Append-only iterable of [`Decision`](_autosummary/ge.memory.html.md#ge.memory.Decision) records.

Backed by issue/PR comments tagged with `<!-- ge:decision -->` on a
single target (issue or PR). Iteration fetches all comments from
GitHub, filters by tag, and yields parsed decisions in chronological
order.

Significant choices and course-corrections should be appended here so
they survive into future sessions. Micro-decisions belong in local
scratch and should be summarised at handover.

#### append(summary, `*`, rationale='', metadata=None)

Post a tagged comment recording this decision.

Returns the [`Decision`](_autosummary/ge.memory.html.md#ge.memory.Decision) (with `url` and `created_at`
populated from the GitHub response on success).

* **Return type:**
  [`Decision`](_autosummary/ge.memory.html.md#ge.memory.Decision)

### *class* ge.memory.RoadmapStore(repo, issue_number, `*`, cache_dir=None)

Bases: [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)

A `MutableMapping[task_id, TaskRecord]` over a roadmap issue.

Iteration yields task ids in roadmap order. Mutations rewrite the
roadmap issue body in place; the local cache is updated on success.

Initialise via [`github_memory()`](_autosummary/ge.memory.html.md#ge.memory.github_memory) or directly with `(repo, issue)`.
The roadmap issue body should contain (or will be augmented with) a
block:

```default
<!-- ge:roadmap:begin -->
- [ ] Task one
- [x] Task two
<!-- ge:roadmap:end -->
```

Tasks outside the block are ignored.

#### append(title, `*`, state=TaskState.todo)

Add a new task to the end of the roadmap.

* **Return type:**
  [`TaskRecord`](_autosummary/ge.memory.html.md#ge.memory.TaskRecord)

#### hydrate()

Refresh the local cache from GitHub and return the current task list.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`TaskRecord`](_autosummary/ge.memory.html.md#ge.memory.TaskRecord)]

#### next_todo()

Return the first `todo` task in roadmap order, or None.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`TaskRecord`](_autosummary/ge.memory.html.md#ge.memory.TaskRecord)]

### *class* ge.memory.TaskRecord(id, title, state=TaskState.todo, metadata=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A single roadmap task.

`id` is a stable slug derived from the title. `metadata` holds any
extra agent-attached fields (e.g. links to PRs).

### *class* ge.memory.TaskState(\*values)

Bases: [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Roadmap task lifecycle state.

### *class* ge.memory.TriageBacklog(repo, tracking_issue, `*`, cache_dir=None)

Bases: [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)

Cross-repo triage backlog.

Keys are issue refs of the form `"owner/repo#N"`; values are
[`TriageEntry`](_autosummary/ge.memory.html.md#ge.memory.TriageEntry). Iteration order is the agent-chosen resolution
order (the `order` field).

Backed by a *tracking issue* whose body holds a JSON block between
`<!-- ge:triage:begin -->` / `end`. This keeps the implementation
free of GraphQL/Project dependencies while preserving full cross-repo
semantics — fully-qualified refs do the heavy lifting.

Switching to a GitHub Project backend later is a swap of this class’s
I/O methods; the public interface stays the same.

### *class* ge.memory.TriageEntry(ref, verdict, order=0, rationale='', metadata=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A cross-repo triage backlog entry.

### *class* ge.memory.TriageVerdict(\*values)

Bases: [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

Triage classification for an issue.

### ge.memory.check_requirements(`*`, require_project_scope=False)

Verify external prerequisites for the memory layer.

Returns a dict `{"ok": bool, "gh": ..., "auth": ..., "scopes": [...],
"missing": [...]}`. Raises `EnvironmentError` with actionable
install instructions if a hard requirement is missing.

Set `require_project_scope=True` if you plan to swap the triage
backend to a GitHub Project.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### ge.memory.github_memory(repo, `*`, roadmap_issue=None, decisions_target=None, triage_issue=None, cache_dir=None)

Bundle the three stores into a “mall” dict keyed by name.

Each store is only constructed if its target was provided. `roadmap`
requires `roadmap_issue`; `decisions` requires `decisions_target`
(the issue or PR number where decisions are logged); `triage`
requires `triage_issue` (the tracking issue holding the JSON block).

```pycon
>>> # mall = github_memory('owner/repo', roadmap_issue=1, decisions_target=1)
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`object`](https://docs.python.org/3/builtins/functions.html#object)]


# _autosummary/ge.provenance.html.md

# ge.provenance

Post provenance: which identity an AI-authored GitHub post is signed as.

Every post ge makes is one of two classes:

- `relayed`: the operator directed it and it is their work. It always goes out as
  the operator: the `gh` account, as written. Issues filed from the operator’s
  records ([`ge.batch`](_autosummary/ge.batch.html.md#module-ge.batch)), status changes ([`ge.status`](_autosummary/ge.status.html.md#module-ge.status)) and the shared
  roadmap and triage bodies ([`ge.memory`](_autosummary/ge.memory.html.md#module-ge.memory)) are relayed.
- `ai`: the agent’s own words: a question it asks or closes in [`ge.qa`](_autosummary/ge.qa.html.md#module-ge.qa), a
  decision it logs in [`ge.memory.DecisionLog`](_autosummary/ge.memory.html.md#ge.memory.DecisionLog). How it is signed is the one
  setting, `GE_POST_PROVENANCE`:

| Mode       | An `ai` post is                                                                                                                                                                                                                                 |
|------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `operator` | posted by the `gh` account, as written. **The default**: ge’s<br/>behaviour before this setting existed.                                                                                                                                        |
| `footer`   | posted by the `gh` account, signed with a footer, so a reader<br/>(and [`ge.qa`](_autosummary/ge.qa.html.md#module-ge.qa)) can tell the agent’s posts from the<br/>operator’s on a single account.                             |
| `token`    | posted with the token in `GE_AI_GH_TOKEN`: a second account’s<br/>token, or a GitHub App installation token (the app is then the<br/>author). Such a token expires after an hour: for a longer run<br/>give a *token provider* instead (below). |

**Tokens that expire.** In `token` mode the token comes from a provider, a callable
returning a fresh token, which [`gh_env()`](_autosummary/ge.provenance.html.md#ge.provenance.gh_env) calls for each post. Set
`GE_AI_GH_TOKEN_CMD` to a command that prints one (it is split like a shell line, run
without a shell, and it must print a newly minted token alone; the token is cached for [`TOKEN_TTL_SEC`](_autosummary/ge.provenance.html.md#ge.provenance.TOKEN_TTL_SEC), safely under an App
token’s hour, so a run mints a few tokens, not one per post), or pass
`ProvenanceSettings(token_provider=...)`. The fixed `GE_AI_GH_TOKEN` stays the
default provider. [`CachedToken`](_autosummary/ge.provenance.html.md#ge.provenance.CachedToken) is the cache, with an injectable clock.

In `footer` and `token` modes an `ai` post ends with a signature: an invisible
marker ([`AI_MARKER`](_autosummary/ge.provenance.html.md#ge.provenance.AI_MARKER)), then the footer in `footer` mode. [`is_ai_post()`](_autosummary/ge.provenance.html.md#ge.provenance.is_ai_post)
recognises it whatever the account.

Callers resolve the settings once ([`resolve_settings()`](_autosummary/ge.provenance.html.md#ge.provenance.resolve_settings), which also checks that
`token` mode has its token) and pass them to [`sign()`](_autosummary/ge.provenance.html.md#ge.provenance.sign) and [`gh_env()`](_autosummary/ge.provenance.html.md#ge.provenance.gh_env).

```pycon
>>> s = ProvenanceSettings(mode="footer")
>>> signed = sign("Squash or rebase?", settings=s)
>>> is_ai_post(signed), unsign(signed)
(True, 'Squash or rebase?')
>>> sign("Squash or rebase?", settings=ProvenanceSettings())
'Squash or rebase?'
>>> sign("Filed for you.", post_class="relayed", settings=s)
'Filed for you.'
```

### Module Attributes

| [`MODE_ENV`](_autosummary/ge.provenance.html.md#ge.provenance.MODE_ENV)      | `operator` (default), `footer` or `token`.                               |
|----------------------------------------------------------------|--------------------------------------------------------------------------|
| [`TOKEN_ENV`](_autosummary/ge.provenance.html.md#ge.provenance.TOKEN_ENV)     | Where `token` mode reads the AI identity's token from.                   |
| [`TOKEN_CMD_ENV`](_autosummary/ge.provenance.html.md#ge.provenance.TOKEN_CMD_ENV) | A command that prints a fresh token (a provider for tokens that expire). |
| [`TOKEN_TTL_SEC`](_autosummary/ge.provenance.html.md#ge.provenance.TOKEN_TTL_SEC) | an App installation token lives 60 minutes.                              |
| [`AI_MARKER`](_autosummary/ge.provenance.html.md#ge.provenance.AI_MARKER)     | Invisible on GitHub; starts the signature of an AI-originated post.      |

### Functions

| [`command_token`](_autosummary/ge.provenance.html.md#ge.provenance.command_token)(argv, \*[, run])              | The token a command prints, alone.                                                                                                            |
|----------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------|
| [`gh_env`](_autosummary/ge.provenance.html.md#ge.provenance.gh_env)(\*[, post_class, settings, environ]) | The environment `gh` runs with for this post, or `None` for the default.                                                                      |
| [`is_ai_post`](_autosummary/ge.provenance.html.md#ge.provenance.is_ai_post)(body)                            | Does this post end with the signature [`sign()`](_autosummary/ge.provenance.html.md#ge.provenance.sign) adds?                                           |
| [`resolve_settings`](_autosummary/ge.provenance.html.md#ge.provenance.resolve_settings)([settings, environ])       | `settings`, or the environment's; raises at once when `token` mode has no token, so a run fails when it starts rather than at its first post. |
| [`settings_from_env`](_autosummary/ge.provenance.html.md#ge.provenance.settings_from_env)([environ])                | The settings from `GE_POST_PROVENANCE` (unset or empty: `operator`).                                                                          |
| [`sign`](_autosummary/ge.provenance.html.md#ge.provenance.sign)(body, \*[, post_class, settings])      | The body to post: unchanged unless an `ai` post in a non-default mode.                                                                        |
| [`unsign`](_autosummary/ge.provenance.html.md#ge.provenance.unsign)(body)                                | The body as written: everything from the signature on removed.                                                                                |

### Classes

| [`CachedToken`](_autosummary/ge.provenance.html.md#ge.provenance.CachedToken)(mint, \*[, ttl, clock])     | A token provider that mints through `mint` and reuses the result for `ttl` seconds.   |
|------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------|
| [`ProvenanceSettings`](_autosummary/ge.provenance.html.md#ge.provenance.ProvenanceSettings)([mode, footer, ...]) | How `ai` posts are signed.                                                            |

### ge.provenance.AI_MARKER *= '<!-- ge:ai-post -->'*

Invisible on GitHub; starts the signature of an AI-originated post.

### *class* ge.provenance.CachedToken(mint, \*, ttl=2700, clock=<built-in function time>)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A token provider that mints through `mint` and reuses the result for `ttl` seconds.

`clock` is injectable so expiry is testable. The default is wall-clock time:
a monotonic clock stops while the machine sleeps, but a token’s hour does not.

```pycon
>>> now = [0.0]; n = iter('abc')
>>> t = CachedToken(lambda: next(n), ttl=10, clock=lambda: now[0])
>>> t(), t()
('a', 'a')
>>> now[0] = 11; t()
'b'
```

### ge.provenance.MODE_ENV *= 'GE_POST_PROVENANCE'*

`operator` (default), `footer` or `token`.

* **Type:**
  The setting

### *class* ge.provenance.ProvenanceSettings(mode='operator', footer="<sub>Posted by an AI agent on the operator's behalf.</sub>", token_env='GE_AI_GH_TOKEN', token_provider=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

How `ai` posts are signed. [`settings_from_env()`](_autosummary/ge.provenance.html.md#ge.provenance.settings_from_env) reads the setting;
`footer`, `token_env` and `token_provider` are for callers that construct
settings themselves. `token_provider` (`token` mode; default `None`: read
`token_env`) is called for each post and returns the token to post with.

### ge.provenance.TOKEN_CMD_ENV *= 'GE_AI_GH_TOKEN_CMD'*

A command that prints a fresh token (a provider for tokens that expire).

### ge.provenance.TOKEN_ENV *= 'GE_AI_GH_TOKEN'*

Where `token` mode reads the AI identity’s token from.

### ge.provenance.TOKEN_TTL_SEC *= 2700*

an App installation token lives 60 minutes.

* **Type:**
  How long a minted token is reused

### ge.provenance.command_token(argv, \*, run=<function run>)

The token a command prints, alone. Errors name the command, never its output.

```pycon
>>> command_token(['echo', ' t0k '])
't0k'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.provenance.gh_env(`*`, post_class='ai', settings=None, environ=None)

The environment `gh` runs with for this post, or `None` for the default.

`token` mode puts the AI identity’s token in `GH_TOKEN` and
`GH_ENTERPRISE_TOKEN` (which `gh` prefers over its stored login) for
`ai` posts. The token is asked of the settings’ provider at each call, so a token
that expires is renewed between posts.

```pycon
>>> gh_env(settings=ProvenanceSettings()) is None
True
>>> env = gh_env(settings=ProvenanceSettings(mode='token'), environ={'GE_AI_GH_TOKEN': 't0k'})
>>> env['GH_TOKEN'], env['GH_ENTERPRISE_TOKEN']
('t0k', 't0k')
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.provenance.is_ai_post(body)

Does this post end with the signature [`sign()`](_autosummary/ge.provenance.html.md#ge.provenance.sign) adds?

Only a marker in the signature position counts (at most one line after it), so
a reply that quotes an AI post and goes on is still the person’s own.

```pycon
>>> is_ai_post('b\n\n<!-- ge:ai-post -->\n<sub>by a bot</sub>')
True
>>> is_ai_post('> b\n> <!-- ge:ai-post -->\n\nUse B.\nThanks.')
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### ge.provenance.resolve_settings(settings=None, `*`, environ=None)

`settings`, or the environment’s; raises at once when `token` mode has
no token, so a run fails when it starts rather than at its first post.

* **Return type:**
  [`ProvenanceSettings`](_autosummary/ge.provenance.html.md#ge.provenance.ProvenanceSettings)

### ge.provenance.settings_from_env(environ=None)

The settings from `GE_POST_PROVENANCE` (unset or empty: `operator`).

```pycon
>>> settings_from_env({}).mode
'operator'
>>> settings_from_env({'GE_POST_PROVENANCE': ' Footer '}).mode
'footer'
>>> settings_from_env({'GE_POST_PROVENANCE': 'token', 'GE_AI_GH_TOKEN_CMD': 'echo t0k'}).token_provider()
't0k'
```

* **Return type:**
  [`ProvenanceSettings`](_autosummary/ge.provenance.html.md#ge.provenance.ProvenanceSettings)

### ge.provenance.sign(body, `*`, post_class='ai', settings=None)

The body to post: unchanged unless an `ai` post in a non-default mode.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.provenance.unsign(body)

The body as written: everything from the signature on removed.

```pycon
>>> unsign(sign('a', settings=ProvenanceSettings(mode='footer', footer='old')))
'a'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/ge.run.html.md

# ge.run

Autonomous-execution runner — Layer 3.

Launches `claude` in headless mode in a loop, one invocation per work
unit. State persists between iterations *only* through GitHub-backed
memory ([`ge.memory`](_autosummary/ge.memory.html.md#module-ge.memory)); each session starts with a fresh context
window and rehydrates from the roadmap / triage backlog.

Two entry points:

- [`run_roadmap()`](_autosummary/ge.run.html.md#ge.run.run_roadmap) — drive a roadmap issue end to end.
- [`run_triage()`](_autosummary/ge.run.html.md#ge.run.run_triage)  — drive a cross-repo triage backlog (Phase A or B).

The permission-mode choice (`auto` vs `bypass`) lives here because
SKILL.md files cannot set `--permission-mode` — that is a launch-time
flag on `claude`.

What a spawned session can see is decided here too ([`SessionScope`](_autosummary/ge.run.html.md#ge.run.SessionScope)):
the cwd picks which `CLAUDE.md` files load (the cwd’s and its ancestors’), an
`--add-dir` contributes its skills but never its `CLAUDE.md`, and each one
widens the skill listing toward the budget past which descriptions are dropped
silently. So the runner warns when the cwd is outside every package checkout,
adds directories only when asked, puts any add-dir’s `CLAUDE.md` and the requested routing
documents into the prompt as the first Read, names the skills to load, and
returns the scope with the run so a later diagnosis can see it.

Token / context exhaustion is *not* a failure: it ends the current
session; the loop’s next iteration just rehydrates and continues. A
session terminated by the permission-denial cap *is* a failure: the
runner retries once and then escalates.

### Functions

| [`package_root`](_autosummary/ge.run.html.md#ge.run.package_root)([path])                              | The git checkout holding *path* (default: the current directory), or `None`.   |
|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------|
| [`run_roadmap`](_autosummary/ge.run.html.md#ge.run.run_roadmap)(repo, roadmap_issue, \*[, mode, ...]) | Drive a roadmap issue to completion.                                           |
| [`run_triage`](_autosummary/ge.run.html.md#ge.run.run_triage)(repos, \*, tracking_repo, ...[, ...])  | Drive a cross-repo triage backlog.                                             |

### Classes

| [`SessionResult`](_autosummary/ge.run.html.md#ge.run.SessionResult)(iteration, returncode, stdout, ...)   | Outcome of a single `claude` invocation.                          |
|------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------|
| [`SessionScope`](_autosummary/ge.run.html.md#ge.run.SessionScope)(cwd[, add_dirs, read_first, ...])      | What one spawned `claude` session can see, decided by the runner. |

### *class* ge.run.SessionResult(iteration, returncode, stdout, stderr, duration_sec)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Outcome of a single `claude` invocation.

#### *property* killed_by_denial_cap *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

did Claude Code terminate due to the denial cap?

* **Type:**
  Heuristic

### *class* ge.run.SessionScope(cwd, add_dirs=(), read_first=(), skills=(), model=None, effort=None, warnings=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What one spawned `claude` session can see, decided by the runner.

- `cwd`: where the session starts, so whose `CLAUDE.md` loads.
- `add_dirs`: further directories the run must *edit*, passed as
  `--add-dir`. Each one adds its skills to the listing; none adds its
  `CLAUDE.md`, which is why those become first Reads.
- `read_first`: routing documents the prompt tells the session to Read
  before anything else (absolute paths).
- `skills`: skills to load by name, beyond the runner’s own. A skill named
  in the prompt is invocable even when the listing shows it name-only.
- `model` / `effort`: `claude --model` / `--effort`, when set.
- `warnings`: why this scope may not load the work’s instructions.

```pycon
>>> scope = SessionScope(cwd=Path("/w/pkg"), add_dirs=(Path("/w/lib"),), model="opus")
>>> scope.cli_args()
('--add-dir', '/w/lib', '--model', 'opus')
```

#### as_dict()

JSON-ready, for the run’s result and its decision log.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### *classmethod* build(`*`, cwd=None, add_dirs=(), read_first=(), skills=(), model=None, effort=None)

A scope from loose arguments, checked before anything is spawned.

`cwd` defaults to the current directory. Directories must exist; relative
add-dirs resolve against the current directory, relative `read_first`
paths against the scope’s cwd (both become absolute). Every add-dir’s
instruction file is added to `read_first`. A cwd outside every git
checkout is kept, with a warning (`OUTSIDE_A_CHECKOUT`).

* **Return type:**
  [`SessionScope`](_autosummary/ge.run.html.md#ge.run.SessionScope)

#### cli_args()

The `claude` flags this scope adds (after `-p` and the permission flags).

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

#### prompt_preamble()

The lines that open the prompt: the first Reads, then the skills to load.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.run.package_root(path=None)

The git checkout holding *path* (default: the current directory), or `None`.

A session’s `CLAUDE.md` comes from its cwd and the cwd’s ancestors, so any
directory inside a package checkout loads the package’s instructions (and a
subdirectory adds its own). A directory outside every checkout, such as a
projects root or a scratch folder, loads none of the work’s.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]

### ge.run.run_roadmap(repo, roadmap_issue, `*`, mode='auto', decisions_target=None, max_sessions=50, cwd=None, add_dirs=(), read_first=(), skills=(), model=None, effort=None, on_session=None)

Drive a roadmap issue to completion.

Each iteration is one headless `claude` invocation that performs
exactly one roadmap step. The loop terminates when:

- no todo tasks remain (`status='completed'`),
- two consecutive sessions hit the denial cap (`status='escalated_denial_cap'`),
- a session exits non-zero for another reason (`status='escalated_error'`),
- or `max_sessions` is reached.

* **Parameters:**
  * **repo** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – `"owner/repo"` containing the roadmap issue.
  * **roadmap_issue** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – the roadmap issue number.
  * **mode** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – `"auto"` (default) or `"bypass"`.
  * **decisions_target** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`int`](https://docs.python.org/3/builtins/functions.html#int)]) – issue/PR number to log decisions on. Defaults
    to `roadmap_issue`.
  * **max_sessions** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – safety ceiling on total iterations.
  * **cwd** ([`Union`](https://docs.python.org/3/library/typing.html#typing.Union)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path), [`None`](https://docs.python.org/3/builtins/constants.html#None)]) – where the spawned `claude` starts, so whose `CLAUDE.md` it
    loads. Defaults to the current directory. A cwd outside every git
    checkout (a projects root, a scratch folder) loads no package’s
    instructions: it is kept, and named in the scope’s `warnings`.
  * **add_dirs** ([`Iterable`](https://docs.python.org/3/library/typing.html#typing.Iterable)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]) – directories the run must edit besides `cwd` (`--add-dir`);
    their `CLAUDE.md` files become first Reads, since an add-dir’s
    never loads.
  * **read_first** ([`Iterable`](https://docs.python.org/3/library/typing.html#typing.Iterable)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – routing documents the session must Read first.
  * **skills** ([`Iterable`](https://docs.python.org/3/library/typing.html#typing.Iterable)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – skills to load by name, beyond `ge-autonomous-execution` and
    `ge-roadmap-execution`.
  * **model** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – `claude --model` / `--effort`.
  * **effort** ([`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – `claude --model` / `--effort`.
  * **on_session** – optional callable invoked with each [`SessionResult`](_autosummary/ge.run.html.md#ge.run.SessionResult).
* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

The result carries `scope` ([`SessionScope.as_dict()`](_autosummary/ge.run.html.md#ge.run.SessionScope.as_dict)), so a later
diagnosis can see what the sessions could see.

### ge.run.run_triage(repos, `*`, tracking_repo, tracking_issue, phase='analyze', mode='auto', max_sessions=50, cwd=None, add_dirs=(), read_first=(), skills=(), model=None, effort=None, on_session=None)

Drive a cross-repo triage backlog.

`phase='analyze'` runs Phase A (classify + order); a single
iteration is normally enough. `phase='execute'` runs Phase B
(one fix-and-PR per iteration); the loop terminates when no
unactioned `fixable` entries remain.

The triage backlog lives in `tracking_repo#tracking_issue` (see
[`ge.memory.TriageBacklog`](_autosummary/ge.memory.html.md#ge.memory.TriageBacklog)). `cwd`, `add_dirs`, `read_first`,
`skills`, `model` and `effort` scope each spawned session, as for
[`run_roadmap()`](_autosummary/ge.run.html.md#ge.run.run_roadmap); the result carries `scope`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)


# _autosummary/ge.status.html.md

# ge.status

GitHub’s native issue statuses: read, set and search them.

GitHub issues carry a *status* (public preview since 2026-11-23): one of a fixed
set, each in a *category* that decides whether the issue is open or closed.

| Status      | Category    | State   | State reason   |
|-------------|-------------|---------|----------------|
| Backlog     | backlog     | open    |                |
| Todo        | planned     | open    |                |
| In progress | started     | open    |                |
| In review   | started     | open    |                |
| Done        | completed   | closed  | completed      |
| Not planned | not_planned | closed  | not_planned    |
| Duplicate   | duplicate   | closed  | duplicate      |

Setting a closed status closes the issue and setting an open one reopens it, so
the status is the single field to write. GitHub also moves it on its own:
assigning a person moves Backlog to Todo, linking a draft PR moves it to In
progress, linking an open PR (or marking the draft ready) moves it to In review,
closing moves it to Done, and **reopening resets it to Backlog**.

Everything goes through the `gh` CLI (REST `status` field; GraphQL only for
Duplicate, which needs the original issue). Where statuses are not available
(the preview has not reached that repository, or the viewer cannot see them),
[`issue_status()`](_autosummary/ge.status.html.md#ge.status.issue_status) returns `None` and callers fall back on open/closed.

```pycon
>>> normalize_status('in-progress')
'In progress'
>>> normalize_status('TODO')
'Todo'
>>> status_query('In progress')
'status:"In progress"'
```

### Module Attributes

| [`ISSUE_STATUSES`](_autosummary/ge.status.html.md#ge.status.ISSUE_STATUSES)    | GitHub's status names, in display order.                        |
|--------------------------------------------------------------------|-----------------------------------------------------------------|
| [`CLAIM_CATEGORY`](_autosummary/ge.status.html.md#ge.status.CLAIM_CATEGORY)    | someone is working on the issue.                                |
| [`SEARCH_RESULT_CAP`](_autosummary/ge.status.html.md#ge.status.SEARCH_RESULT_CAP) | GitHub's search API serves at most this many results per query. |

### Functions

| [`is_claimed`](_autosummary/ge.status.html.md#ge.status.is_claimed)(issue)                                  | Whether the issue's status says someone is working on it (In progress or In review: category `started`).                                                                                                                                      |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`issue_status`](_autosummary/ge.status.html.md#ge.status.issue_status)(repo, number)                         | The issue's status name, or `None` when it has none or statuses are not available for this repository.                                                                                                                                        |
| [`issues_with_status`](_autosummary/ge.status.html.md#ge.status.issues_with_status)(status, \*[, repo, owner, ...]) | Yield issues in one status, across a repository or a whole owner.                                                                                                                                                                             |
| [`normalize_status`](_autosummary/ge.status.html.md#ge.status.normalize_status)(name, \*[, statuses])             | Return the exact status name GitHub expects for a loosely spelled one.                                                                                                                                                                        |
| [`planning_statuses`](_autosummary/ge.status.html.md#ge.status.planning_statuses)(owner)                           | The statuses available to an owner's repositories, in display order, as `[{'id', 'name', 'category', 'state', 'state_reason'}]` (`id` is the GraphQL node id); `None` when issue statuses are not available to that owner, or cannot be read. |
| [`set_issue_status`](_autosummary/ge.status.html.md#ge.status.set_issue_status)(repo, number, status, \*[, ...])  | Set an issue's status; GitHub closes or reopens it to match.                                                                                                                                                                                  |
| [`status_category`](_autosummary/ge.status.html.md#ge.status.status_category)(issue)                             | The status's category key in a REST or GraphQL issue payload, or `None`.                                                                                                                                                                      |
| [`status_name`](_autosummary/ge.status.html.md#ge.status.status_name)(issue)                                 | The status name in a REST or GraphQL issue payload, or `None`.                                                                                                                                                                                |
| [`status_query`](_autosummary/ge.status.html.md#ge.status.status_query)(status, \*[, statuses])               | The search qualifier for one status (exact name, quoted).                                                                                                                                                                                     |

### ge.status.CLAIM_CATEGORY *= 'started'*

someone is working on the issue.
GitHub advises matching statuses by category key or id rather than by name.

* **Type:**
  The category of In progress and In review

### ge.status.ISSUE_STATUSES *= ('Backlog', 'Todo', 'In progress', 'In review', 'Done', 'Not planned', 'Duplicate')*

GitHub’s status names, in display order. The set is fixed by GitHub during
the preview; [`planning_statuses()`](_autosummary/ge.status.html.md#ge.status.planning_statuses) reads the live set for one owner.

### ge.status.SEARCH_RESULT_CAP *= 1000*

GitHub’s search API serves at most this many results per query.

### ge.status.is_claimed(issue)

Whether the issue’s status says someone is working on it (In progress or
In review: category `started`).

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### ge.status.issue_status(repo, number)

The issue’s status name, or `None` when it has none or statuses are
not available for this repository.

```pycon
>>> # issue_status('owner/repo', 42)  # -> 'In progress'
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### ge.status.issues_with_status(status, `*`, repo=None, owner=None, extra_query='', limit=100, statuses=('Backlog', 'Todo', 'In progress', 'In review', 'Done', 'Not planned', 'Duplicate'))

Yield issues in one status, across a repository or a whole owner.

Each item is `{'repo', 'number', 'title', 'url', 'status', 'state',
'updated_at', 'assignees', 'labels'}`, most recently updated first.
`extra_query` adds search terms (`'label:bug'`, `'updated:<2026-11-01'`).
At most `SEARCH_RESULT_CAP` results are reachable through search.

```pycon
>>> # list(issues_with_status('In progress', owner='octocat'))
```

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/typing.html#typing.Iterator)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.status.normalize_status(name, `*`, statuses=('Backlog', 'Todo', 'In progress', 'In review', 'Done', 'Not planned', 'Duplicate'))

Return the exact status name GitHub expects for a loosely spelled one.

Case, hyphens and underscores are ignored (`in-progress`, `NOT_PLANNED`).

```pycon
>>> normalize_status('not_planned')
'Not planned'
>>> normalize_status('doing')
Traceback (most recent call last):
  ...
ValueError: Unknown issue status 'doing'. Valid: Backlog, Todo, In progress, In review, Done, Not planned, Duplicate
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.status.planning_statuses(owner)

The statuses available to an owner’s repositories, in display order, as
`[{'id', 'name', 'category', 'state', 'state_reason'}]` (`id` is the
GraphQL node id); `None` when issue statuses are not available to that
owner, or cannot be read.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`list`](https://docs.python.org/3/builtins/stdtypes.html#list)]

### ge.status.set_issue_status(repo, number, status, `*`, duplicate_of=None, statuses=('Backlog', 'Todo', 'In progress', 'In review', 'Done', 'Not planned', 'Duplicate'))

Set an issue’s status; GitHub closes or reopens it to match.

Returns `{'number', 'state', 'state_reason', 'status'}` as GitHub now
reports them. `Duplicate` needs `duplicate_of` (the original issue’s
number in the same repository). Raises `RuntimeError` when GitHub did not
apply it (issue statuses unavailable in that repository).

Setting an open status on a closed issue reopens it: check the state first
if that is not what you want.

```pycon
>>> # set_issue_status('owner/repo', 42, 'In progress')
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### ge.status.status_category(issue)

The status’s category key in a REST or GraphQL issue payload, or `None`.

```pycon
>>> status_category({'status': {'name': 'In review', 'category': 'started', 'id': 8}})
'started'
>>> status_category({'status': {'name': 'Duplicate', 'category': {'key': 'duplicate'}}})
'duplicate'
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### ge.status.status_name(issue)

The status name in a REST or GraphQL issue payload, or `None`.

```pycon
>>> status_name({'status': {'name': 'Todo', 'category': 'planned', 'id': 3}})
'Todo'
>>> status_name({'state': 'open'}) is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### ge.status.status_query(status, `*`, statuses=('Backlog', 'Todo', 'In progress', 'In review', 'Done', 'Not planned', 'Duplicate'))

The search qualifier for one status (exact name, quoted).

GitHub’s search accepts only the exact status name (any case) here, not the
category key and not a comma list; `no:status` finds issues without one.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/ge.util.html.md

# ge.util

Internal utilities: gh CLI wrapper, subprocess helpers, URL parsing.

### Functions

| [`check_ffmpeg`](_autosummary/ge.util.html.md#ge.util.check_ffmpeg)()                                 | Check if ffmpeg is available.                                                 |
|-------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`default_output_dir`](_autosummary/ge.util.html.md#ge.util.default_output_dir)(repo, number[, kind])       | Compute the default output directory under the user's cache.                  |
| [`ensure_dir`](_autosummary/ge.util.html.md#ge.util.ensure_dir)(path)                               | Create directory if it doesn't exist, return Path.                            |
| [`extract_media_urls`](_autosummary/ge.util.html.md#ge.util.extract_media_urls)(markdown)                   | Extract image and video URLs from GitHub-flavored markdown.                   |
| [`gh_api`](_autosummary/ge.util.html.md#ge.util.gh_api)(endpoint, \*[, method, params, ...])    | Call the GitHub REST API via gh CLI.                                          |
| [`gh_auth_token`](_autosummary/ge.util.html.md#ge.util.gh_auth_token)()                                | Get the gh auth token for github.com, for authenticated downloads.            |
| [`gh_graphql`](_autosummary/ge.util.html.md#ge.util.gh_graphql)(query, \*[, process_env])           | Run a GraphQL query or mutation via `gh api graphql`; return its `data`.      |
| [`parse_github_url`](_autosummary/ge.util.html.md#ge.util.parse_github_url)(url)                          | Parse a full GitHub issue/PR/discussion URL into (owner, repo, number, kind). |
| [`parse_issue_url`](_autosummary/ge.util.html.md#ge.util.parse_issue_url)(url)                           | Parse a full GitHub issue/PR/discussion URL into (owner, repo, number, kind). |
| [`parse_repo_spec`](_autosummary/ge.util.html.md#ge.util.parse_repo_spec)(repo_spec)                     | Parse 'owner/repo' or full GitHub URL into (owner, repo).                     |
| [`resolve_target`](_autosummary/ge.util.html.md#ge.util.resolve_target)(user_input, \*[, current_repo]) | Resolve flexible user input into a structured target for ge workflows.        |
| [`rewrite_media_refs`](_autosummary/ge.util.html.md#ge.util.rewrite_media_refs)(markdown, url_to_local)     | Replace media URLs in markdown with local file paths.                         |

### Exceptions

| [`GraphQLError`](_autosummary/ge.util.html.md#ge.util.GraphQLError)(errors[, data])    | GitHub answered a GraphQL request with `errors`; `.errors` and `.data` keep the reply (`data` may hold the parts that did resolve).   |
|----------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------|
| [`GraphQLNotFound`](_autosummary/ge.util.html.md#ge.util.GraphQLNotFound)(errors[, data]) | Every error in the reply is `NOT_FOUND` (no such repository, issue, discussion...).                                                   |

### *exception* ge.util.GraphQLError(errors, data=None)

Bases: [`RuntimeError`](https://docs.python.org/3/builtins/exceptions.html#RuntimeError)

GitHub answered a GraphQL request with `errors`; `.errors` and `.data`
keep the reply (`data` may hold the parts that did resolve).

### *exception* ge.util.GraphQLNotFound(errors, data=None)

Bases: [`GraphQLError`](_autosummary/ge.util.html.md#ge.util.GraphQLError), [`LookupError`](https://docs.python.org/3/builtins/exceptions.html#LookupError)

Every error in the reply is `NOT_FOUND` (no such repository, issue,
discussion…). A `LookupError`, so `except LookupError` catches it.

### ge.util.check_ffmpeg()

Check if ffmpeg is available.

### ge.util.default_output_dir(repo, number, kind='issue')

Compute the default output directory under the user’s cache.

Returns `~/.cache/ge/<owner>/<repo>/<kind>_<number>`, e.g.
`~/.cache/ge/thorwhalen/dol/issue_42`.

```pycon
>>> import os; home = os.path.expanduser('~')
>>> p = default_output_dir('thorwhalen/dol', 42, 'issue')
>>> str(p) == os.path.join(home, '.cache', 'ge', 'thorwhalen', 'dol', 'issue_42')
True
```

### ge.util.ensure_dir(path)

Create directory if it doesn’t exist, return Path.

### ge.util.extract_media_urls(markdown)

Extract image and video URLs from GitHub-flavored markdown.

Returns list of dicts with keys: url, alt, kind (‘image’, ‘video’, or ‘unknown’).

```pycon
>>> urls = extract_media_urls('![screenshot](https://example.com/img.png)')
>>> urls[0]['kind']
'image'
```

### ge.util.gh_api(endpoint, `*`, method='GET', params=None, paginate=False, raw=False, body=None, process_env=None)

Call the GitHub REST API via gh CLI.

*params* are sent as string fields (`-f`); *body*, a JSON-serialisable
mapping, is sent as the request body instead, for lists and integers
(labels, ids). *process_env*, when given, is the environment `gh` runs with
(see [`ge.provenance.gh_env()`](_autosummary/ge.provenance.html.md#ge.provenance.gh_env)).

```pycon
>>> # gh_api('repos/octocat/Hello-World/issues/1')
>>> # gh_api('repos/o/r/issues', method='POST', body={'title': 't', 'labels': ['bug']})
```

### ge.util.gh_auth_token()

Get the gh auth token for github.com, for authenticated downloads.

```pycon
>>> # token = gh_auth_token()
```

### ge.util.gh_graphql(query, `*`, process_env=None, \*\*variables)

Run a GraphQL query or mutation via `gh api graphql`; return its `data`.

Variables are sent in a JSON body, so integers, lists and nulls keep their
types. A reply carrying `errors` raises [`GraphQLError`](_autosummary/ge.util.html.md#ge.util.GraphQLError)
([`GraphQLNotFound`](_autosummary/ge.util.html.md#ge.util.GraphQLNotFound) when everything missing was simply not found), so a
partial answer is never mistaken for a whole one. `gh` exits non-zero on
such a reply; its JSON is still read, so the error says what GitHub said.
*process_env* is the environment `gh` runs with (so no GraphQL variable may
be called `process_env`).

```pycon
>>> # gh_graphql('query($o: String!) { repositoryOwner(login: $o) { id } }', o='octocat')
```

### ge.util.parse_github_url(url)

Parse a full GitHub issue/PR/discussion URL into (owner, repo, number, kind).

```pycon
>>> parse_github_url('https://github.com/thorwhalen/dol/issues/42')
('thorwhalen', 'dol', 42, 'issue')
>>> parse_github_url('https://github.com/thorwhalen/dol/pull/7')
('thorwhalen', 'dol', 7, 'pr')
>>> parse_github_url('https://github.com/thorwhalen/dol/discussions/5')
('thorwhalen', 'dol', 5, 'discussion')
```

### ge.util.parse_issue_url(url)

Parse a full GitHub issue/PR/discussion URL into (owner, repo, number, kind).

```pycon
>>> parse_github_url('https://github.com/thorwhalen/dol/issues/42')
('thorwhalen', 'dol', 42, 'issue')
>>> parse_github_url('https://github.com/thorwhalen/dol/pull/7')
('thorwhalen', 'dol', 7, 'pr')
>>> parse_github_url('https://github.com/thorwhalen/dol/discussions/5')
('thorwhalen', 'dol', 5, 'discussion')
```

### ge.util.parse_repo_spec(repo_spec)

Parse ‘owner/repo’ or full GitHub URL into (owner, repo).

```pycon
>>> parse_repo_spec('thorwhalen/dol')
('thorwhalen', 'dol')
>>> parse_repo_spec('https://github.com/thorwhalen/dol')
('thorwhalen', 'dol')
>>> parse_repo_spec('https://github.com/thorwhalen/dol/issues/42')
('thorwhalen', 'dol')
```

### ge.util.resolve_target(user_input, `*`, current_repo=None)

Resolve flexible user input into a structured target for ge workflows.

Accepts any of these forms:

> - A GitHub URL: `https://github.com/owner/repo/issues/42`
> - A folder path to pre-prepared context: `~/.cache/ge/owner/repo/issue_42`
> - A bare number: `42` or `#42` (uses *current_repo*)
> - `owner/repo#42` or `owner/repo/42`
> - `owner/repo 42`

Returns a dict with:

> - `repo`: `"owner/repo"` (or None if only a folder was given)
> - `number`: int
> - `kind`: `"issue"` | `"pr"` | `"discussion"` | None
> - `context_dir`: path to pre-prepared context (str or None)
> - `context_md`: path to the context markdown file (str or None)
> - `has_prepared_context`: bool — whether context files already exist
> - `source`: how the input was resolved (`"url"`, `"folder"`,
>   `"number"`, `"repo_number"`)
```pycon
>>> r = resolve_target('https://github.com/owner/repo/issues/42')
>>> r['repo'], r['number'], r['kind'], r['source']
('owner/repo', 42, 'issue', 'url')
```

```pycon
>>> r = resolve_target('#42', current_repo='owner/repo')
>>> r['repo'], r['number'], r['source']
('owner/repo', 42, 'number')
```

```pycon
>>> r = resolve_target('owner/repo#42')
>>> r['repo'], r['number'], r['source']
('owner/repo', 42, 'repo_number')
```

### ge.util.rewrite_media_refs(markdown, url_to_local)

Replace media URLs in markdown with local file paths.

```pycon
>>> md = '![bug](https://example.com/bug.png)'
>>> rewrite_media_refs(md, {'https://example.com/bug.png': 'media/bug.png'})
'![bug](media/bug.png)'
```


# ai-agents.html.md

# For AI agents

`ge` ships artifacts for coding agents alongside its code. This page lists
them, says where each lives in the repository, and points at the
machine-readable copies of this documentation.

## Skills

Skills are folders holding a `SKILL.md` (the [Agent Skills](https://agentskills.io) format): a description that tells an agent when to use it and a body with the procedure. Install one into your agent with `gh skill` (any host: `--agent claude-code`, `copilot`, `cursor`, `codex`, `gemini`), or use the copy bundled in the wheel.

### `ge`

Use when asked to work on a GitHub issue, PR, or discussion. Resolves flexible input (URL, folder, number), confirms with the user, prepares context, and guides the workflow.

```bash
gh skill install addaix/ge ge --agent claude-code
```

Source: [`ge/data/skills/ge`](https://github.com/addaix/ge/tree/HEAD/ge/data/skills/ge) (bundled with the pip package).

### `ge-analyze`

Use when you need to check whether a GitHub issue or PR is still relevant, stale, or already resolved — without preparing full context or downloading media.

```bash
gh skill install addaix/ge ge-analyze --agent claude-code
```

Source: [`ge/data/skills/ge-analyze`](https://github.com/addaix/ge/tree/HEAD/ge/data/skills/ge-analyze) (bundled with the pip package).

### `ge-autonomous-execution`

Behavioural policy for running unattended. Use when you have been launched in headless / auto-permission mode (e.g. by `ge run-roadmap` or `ge run-triage`) and there is no user available to answer questions. Converts every clarifying question into a logged decision so progress continues.

```bash
gh skill install addaix/ge ge-autonomous-execution --agent claude-code
```

Source: [`ge/data/skills/ge-autonomous-execution`](https://github.com/addaix/ge/tree/HEAD/ge/data/skills/ge-autonomous-execution) (bundled with the pip package).

### `ge-context`

Use when you need to prepare, read, or refresh full context for a GitHub issue, PR, or discussion — fetching data, downloading media, and writing structured context documents.

```bash
gh skill install addaix/ge ge-context --agent claude-code
```

Source: [`ge/data/skills/ge-context`](https://github.com/addaix/ge/tree/HEAD/ge/data/skills/ge-context) (bundled with the pip package).

### `ge-cross-repo-triage`

Triage and resolve a cross-repo issue backlog. Use when launched by `ge run-triage` against multiple repos — Phase A classifies and orders issues into a `TriageBacklog`; Phase B executes them one at a time (failing test → confirm red → fix → confirm green → open PR, then stop). Stops at PR; merging is a separate later phase.

```bash
gh skill install addaix/ge ge-cross-repo-triage --agent claude-code
```

Source: [`ge/data/skills/ge-cross-repo-triage`](https://github.com/addaix/ge/tree/HEAD/ge/data/skills/ge-cross-repo-triage) (bundled with the pip package).

### `ge-qa`

Use when an agent needs to ask a collaborator a question on GitHub and act on the answer later, durably and asynchronously: one Discussion per question in the repository’s Q&A category, then find the unanswered ones, detect the answer (marked, or a collaborator’s reply) and read it back. Triggers on ‘ask X on GitHub’, ‘open a question for’, ‘did anyone answer’, ‘check my open questions’, ‘what did they answer’.

```bash
gh skill install addaix/ge ge-qa --agent claude-code
```

Source: [`ge/data/skills/ge-qa`](https://github.com/addaix/ge/tree/HEAD/ge/data/skills/ge-qa) (bundled with the pip package).

### `ge-roadmap-execution`

Execute a roadmap of tasks end-to-end using GitHub as durable memory. Use when launched against a roadmap issue (typically by `ge run-roadmap`) — take the next todo task, do it, verify it, mark it done, log decisions, and repeat. Survives context exhaustion because each work unit rehydrates from GitHub.

```bash
gh skill install addaix/ge ge-roadmap-execution --agent claude-code
```

Source: [`ge/data/skills/ge-roadmap-execution`](https://github.com/addaix/ge/tree/HEAD/ge/data/skills/ge-roadmap-execution) (bundled with the pip package).

### `ge-write-issue`

Use when AUTHORING a GitHub issue, comment, or report that a human will read — especially a non-technical stakeholder, a client, or someone outside the repo. Covers what goes in an issue versus a comment, how to layer detail so the reader can stop early, how to ask a question that actually gets answered, and how to assign it so someone is on the hook. Triggers on: ‘open an issue for’, ‘post this to the issue’, ‘ask the client’, ‘report this back’, ‘write it up as an issue’, ‘file a question’, ‘let them know’, or any request to communicate findings outward through GitHub. This is about WRITING issues; ge-analyze and ge-context are about WORKING ON issues that already exist.

```bash
gh skill install addaix/ge ge-write-issue --agent claude-code
```

Source: [`ge/data/skills/ge-write-issue`](https://github.com/addaix/ge/tree/HEAD/ge/data/skills/ge-write-issue) (bundled with the pip package).

The bundled skills are also on disk after `pip install ge`, under the package’s `data/skills/` directory; link them into an agent without network access with `skill link-skills <that directory>`.

## Instruction files

Files agents read before working in this repository.

- [`.claude/CLAUDE.md`](https://github.com/addaix/ge/tree/HEAD/.claude/CLAUDE.md): read by Claude Code

## Machine-readable documentation

This site publishes the same documentation in forms that fit an agent’s context window:

- [`llms.txt`](https://addaix.github.io/ge/llms.txt): an index of every page with a one-line description ([llms.txt](https://llmstxt.org) format)
- [`ge.md`](https://addaix.github.io/ge/ge.md): the whole documentation as one Markdown file
- `<page>.html.md`: a rendered Markdown twin of every page, advertised from each page’s `<head>` with `<link rel="alternate" type="text/markdown">`
- [`objects.inv`](https://addaix.github.io/ge/objects.inv): the Sphinx inventory: a symbol-to-URL index (`sphobjinv convert plain objects.inv -`)


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-29 00:23 UTC** from commit 9d2735c on branch main, for **ge 0.1.37** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.37) is behind the latest release on PyPI (0.1.38): `pip install ge` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 9d2735c4f271e9aabd19d8fda37554bebbcd3c6b |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/ge             |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/ge                                                                     |
| Run          | 52416181882                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 9d2735c4f271e9aabd19d8fda37554bebbcd3c6b (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.36  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme sphinxawesome_theme) |
| accent        | #356708                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

Latest release: 0.1.38, newer than the documented version (0.1.37).

## Reproduce

```bash
git clone https://github.com/addaix/ge && cd ge
git checkout 9d2735c4f271e9aabd19d8fda37554bebbcd3c6b
pip install "epythet==0.2.36"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).


