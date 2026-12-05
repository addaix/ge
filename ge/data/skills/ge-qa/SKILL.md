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

for item in qa.answered("owner/repo"):  # open, with an answer: act, then close
    act_on(item["answer"]["body"])
    qa.close("owner/repo", item["number"])

# {'source': 'chosen' or 'reply', 'body', 'author', 'url', ...}, or None
qa.answer("owner/repo", 12)
```

Each item from `qa.questions()` (and the two filters) carries `number`, `title`, `url`, `author`, `status` (`unanswered`, `answered`, `closed`) and `answer`.

**What counts as an answer.** The comment marked as the answer wins. Otherwise the latest reply that `accept_reply(comment, question)` accepts. The default accepts an owner, member or collaborator of the repository who is not the asker. To accept only the person you asked: `accept_reply=qa.replies_from("ana")`.

## CLI

```bash
ge qa-ask owner/repo "Squash or rebase for v2?" --body-file q.md --mention ana
ge qa-list owner/repo                      # unanswered (default), JSON lines
ge qa-list owner/repo --status answered    # ready to act on
ge qa-answer owner/repo 12                 # the answer as JSON, or null
ge qa-close owner/repo 12                  # RESOLVED (or --reason OUTDATED / DUPLICATE)
```

## The loop an agent runs

1. Ask, and record the Discussion URL where your next session will find it (the roadmap issue, the ledger).
2. On a later turn, `qa.answered(repo)`: for each, do what the answer says, reply with what you did, then `qa.close`.
3. Never treat a reply from outside the repository as the answer unless you chose that with `accept_reply`.

## Prerequisites

- `gh` authenticated, with write access to the repository's Discussions for `ask` and `close`.
- Discussions enabled and an answerable category; `qa.question_category(repo)` says what exists when it is missing.
