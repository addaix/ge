# ge.qa

Q&A via GitHub Discussions: ask a collaborator a question, then act on the answer.

An agent that needs a person’s decision asks it as a \*\*Discussion in an answerable
category\*\* (`Q&A` by default), **one Discussion per question**, mentioning whoever
should answer. The Q&A category gives each question a machine-readable lifecycle,
which a single container thread with one comment per question would not:

| Status       | Meaning                                                                                                                       |
|--------------|-------------------------------------------------------------------------------------------------------------------------------|
| `unanswered` | open, and nothing answers it: no marked answer, and no<br/>accepted reply that the asker has not replied to since             |
| `answered`   | open, and an answer exists: act on it, [`close()`](#ge.qa.close) it,<br/>then say what you did |
| `closed`     | closed (resolved, outdated or duplicate)                                                                                      |

An answer is the comment marked as the answer (`source='chosen'`) or, failing
that, the latest reply that `accept_reply` accepts (`source='reply'`), threaded
replies included, as long as the asker has not commented after it. So an answer
that asks something back is `answered`; once the asker replies, the question is
`unanswered` again until the person answers that. The default,
[`collaborator_reply()`](#ge.qa.collaborator_reply), accepts a reply from an owner, member or collaborator of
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

| [`DEFAULT_CATEGORY`](#ge.qa.DEFAULT_CATEGORY)       | The Discussion category questions go to.                                                                            |
|-------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------|
| [`TRUSTED_ASSOCIATIONS`](#ge.qa.TRUSTED_ASSOCIATIONS)   | Author associations whose replies count as answers by default.                                                      |
| [`DEFAULT_COMMENT_WINDOW`](#ge.qa.DEFAULT_COMMENT_WINDOW) | How many of a question's latest top-level comments are read to look for a reply.                                    |
| [`DEFAULT_REPLY_WINDOW`](#ge.qa.DEFAULT_REPLY_WINDOW)   | How many of each comment's latest threaded replies are read.                                                        |
| [`DEFAULT_LIMIT`](#ge.qa.DEFAULT_LIMIT)          | How many questions a listing returns at most (after its status filter).                                             |
| [`CLOSE_REASONS`](#ge.qa.CLOSE_REASONS)          | GitHub's `DiscussionCloseReason` values.                                                                            |
| [`QUESTION_STATUSES`](#ge.qa.QUESTION_STATUSES)      | What [`questions()`](#ge.qa.questions) reports for each question (see the module table). |
| [`AcceptReply`](#ge.qa.AcceptReply)            | does this reply answer the question?                                                                                |

### Functions

| [`answer`](#ge.qa.answer)(repo, number, \*\*kwargs)                  | The answer to question *number*, or `None` while there is none.                                                                                                                                |
|----------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`answered`](#ge.qa.answered)(repo, \*\*kwargs)                        | Open questions that have an answer: act on each, [`close()`](#ge.qa.close) it, then say what you did (closing first means a crash in between never acts twice). |
| [`ask`](#ge.qa.ask)(repo, title, body, \*[, mention, ...])        | Open one Discussion for one question; return its `id`, `number`, `url`, `title` and `reused`.                                                                                                  |
| [`close`](#ge.qa.close)(repo, number, \*[, reason, provenance])     | Close question *number* (`RESOLVED`, `OUTDATED` or `DUPLICATE`).                                                                                                                               |
| [`collaborator_reply`](#ge.qa.collaborator_reply)(comment, question)             | Default `accept_reply`: a reply by an owner, member or collaborator who is not the asker.                                                                                                      |
| [`find_answer`](#ge.qa.find_answer)(question, \*[, accept_reply])         | The answer to a raw question node, or `None` while there is none.                                                                                                                              |
| [`mention_line`](#ge.qa.mention_line)(logins)                              | The line that names whoever should answer (`@` added where missing).                                                                                                                           |
| [`question`](#ge.qa.question)(repo, number, \*[, comment_window, ...]) | One question by number, with its `status` and `answer`.                                                                                                                                        |
| [`question_body`](#ge.qa.question_body)(body, \*[, mention])                | The posted body: the mention line first, so the answerer sees it is theirs.                                                                                                                    |
| [`question_category`](#ge.qa.question_category)(repo, \*[, category])           | The repository id and the answerable category questions go to.                                                                                                                                 |
| [`question_status`](#ge.qa.question_status)(question, \*[, accept_reply])     | `closed`, `answered` or `unanswered` (see the module table).                                                                                                                                   |
| [`questions`](#ge.qa.questions)(repo, \*[, category, status, ...])      | The category's questions, newest first, each with its `status` and `answer`.                                                                                                                   |
| [`replies_from`](#ge.qa.replies_from)(\*logins)                            | An `accept_reply` that accepts replies only from these people.                                                                                                                                 |
| [`thread`](#ge.qa.thread)(question)                                  | A raw question's comments and their threaded replies, oldest first.                                                                                                                            |
| [`unanswered`](#ge.qa.unanswered)(repo, \*\*kwargs)                      | Open questions nothing answers yet (keywords as [`questions()`](#ge.qa.questions)).                                                                                 |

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

What [`questions()`](#ge.qa.questions) reports for each question (see the module table).

### ge.qa.TRUSTED_ASSOCIATIONS *= frozenset({'COLLABORATOR', 'MEMBER', 'OWNER'})*

Author associations whose replies count as answers by default.

### ge.qa.answer(repo, number, \*\*kwargs)

The answer to question *number*, or `None` while there is none.

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.qa.answered(repo, \*\*kwargs)

Open questions that have an answer: act on each, [`close()`](#ge.qa.close) it, then say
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

Raises `LookupError` ([`ge.util.GraphQLNotFound`](ge.util.html.md#ge.util.GraphQLNotFound)) when there is no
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

Open questions nothing answers yet (keywords as [`questions()`](#ge.qa.questions)).

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/typing.html#typing.Iterator)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]
