---
name: ge-qa
description: "Use when an agent needs to ask a collaborator a question on GitHub and act on the answer later, durably and asynchronously: one Discussion per question in the repository's Q&A category, then find the unanswered ones, detect the answer (marked, or a collaborator's reply) and read it back. Triggers on 'ask X on GitHub', 'open a question for', 'did anyone answer', 'check my open questions', 'what did they answer'."
---

# ge-qa: ask on GitHub, act on the answer

A question an agent needs answered by a person goes in a **Discussion, one per question**, in an answerable category (`Q&A` by default), mentioning whoever should answer. The Q&A format gives each question a lifecycle an agent can read: open or closed, and an answer slot (`answerChosenAt`). A single thread with one comment per question has no per-item status, so an agent could not tell which were resolved.

## When to use it, and when not

- **Use it** for a question to a collaborator on a repository with Discussions on, when the answer can wait and should stay on record next to the code.
- **Not** for a chore only the owner can do (a token, a purchase, a sign-off): that is a `manual-task` issue (the `needs-human` skill).
- **Not** on a public repository for anything personal (money, clients, credentials, the owner's own work): the `ge-write-issue` rules on public trackers apply here too.
- Write the question itself with `ge-write-issue`: the question first, the options with a recommendation, then the context.

## Python

```python
from ge import qa

q = qa.ask("owner/repo", "Squash or rebase for v2?", body, mention=["ana"])

for item in qa.unanswered("owner/repo"):  # open, nothing answering it yet
    print(item["number"], item["title"])

for item in qa.answered("owner/repo"):  # open, with an answer
    act_on(item["answer"]["body"])
    qa.close("owner/repo", item["number"])  # close first, then say what you did

# {'source': 'chosen' or 'reply', 'body', 'author', 'url', ...}, or None
qa.answer("owner/repo", 12)
```

Each item from `qa.questions()` (and the two filters) carries `number`, `title`, `url`, `author`, `status` (`unanswered`, `answered`, `closed`) and `answer`.

**What counts as an answer.** The comment marked as the answer wins. Otherwise the latest reply, threaded replies included, that `accept_reply(comment, question)` accepts, as long as the asker has not commented after it. The default accepts an owner, member or collaborator of the repository who is not the asker. To accept only the person you asked: `accept_reply=qa.replies_from("ana")`.

- **An answer may be a question back** ("2.0 or 2.1?"). Read it before acting: if it asks something, reply; the question then reads `unanswered` until the person answers that.
- **Asking from the account that will answer** (the agent posts as the owner, and the owner answers): with the default `GE_POST_PROVENANCE=operator`, no reply passes, because the asker and the answerer are the same login; the answer counts once it is marked, so say so in the question. With `GE_POST_PROVENANCE=footer` (or `token`), the agent's posts are marked and a plain reply from the owner counts.
- `ask` returns an open question with the same title instead of posting it twice (`reused: true`), so retrying after a crash is safe; `reuse=False` (`--ask-again`) posts anyway.
- Listings read the latest 20 comments and 10 replies under each (`comment_window`, `reply_window`); a very long thread can hide an older answer.

## CLI

```bash
ge qa-ask owner/repo "Squash or rebase for v2?" --body-file q.md --mention ana
ge qa-list owner/repo                      # unanswered (default), JSON lines
ge qa-list owner/repo --status answered    # ready to act on (also: closed, open, all)
ge qa-answer owner/repo 12                 # the answer as JSON, or null
ge qa-close owner/repo 12                  # RESOLVED (or --reason OUTDATED / DUPLICATE)
```

## The loop an agent runs

1. Ask, and record the Discussion URL where your next session will find it (the roadmap issue, the ledger).
2. On a later turn, `qa.answered(repo)`: for each, read the answer; if it asks something back, reply and move on. Otherwise do what it says, `qa.close` it, then reply with what you did. Closing before replying means a crash in between never acts twice.
3. Never treat a reply from outside the repository as the answer unless you chose that with `accept_reply`.

## Prerequisites

- `gh` authenticated, with write access to the repository's Discussions for `ask` and `close`.
- Discussions enabled and an answerable category; `qa.question_category(repo)` says what exists when it is missing.
