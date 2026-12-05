"""Q&A via GitHub Discussions: ask a collaborator a question, then act on the answer.

An agent that needs a person's decision asks it as a **Discussion in an answerable
category** (``Q&A`` by default), **one Discussion per question**, mentioning whoever
should answer. The Q&A category gives each question a machine-readable lifecycle,
which a single container thread with one comment per question would not:

=================  ===========================================================
Status             Meaning
=================  ===========================================================
``unanswered``     open, no answer marked, no accepted reply yet
``answered``       open, and an answer exists: act on it, then :func:`close`
``closed``         closed (resolved, outdated or duplicate)
=================  ===========================================================

An answer is the comment marked as the answer (``source='chosen'``) or, failing
that, the latest reply that ``accept_reply`` accepts (``source='reply'``). The
default, :func:`collaborator_reply`, accepts a reply from an owner, member or
collaborator of the repository who is not the asker; pass your own predicate to
accept, say, only replies from the person the question was for.

Everything goes through the ``gh`` CLI (GraphQL: Discussions have no REST API).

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
"""

from typing import Callable, Iterable, Iterator, Optional

from ge.util import gh_graphql, parse_repo_spec

DEFAULT_CATEGORY = "Q&A"
"""The Discussion category questions go to. It must be *answerable* (GitHub's
"Question / Answer" format), which is what gives a question its answer slot."""

TRUSTED_ASSOCIATIONS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})
"""Author associations whose replies count as answers by default."""

DEFAULT_COMMENT_WINDOW = 20
"""How many of a question's latest comments are read to look for a reply."""

DEFAULT_LIMIT = 50
"""How many questions a listing returns at most."""

CLOSE_REASONS = ("RESOLVED", "OUTDATED", "DUPLICATE")
"""GitHub's ``DiscussionCloseReason`` values."""

_PAGE_SIZE = 50  # GitHub caps a connection page at 100; nested comments cost more.

AcceptReply = Callable[[dict, dict], bool]
"""``accept_reply(comment, question) -> bool``: does this reply answer the question?"""


# --------------------------------------------------------------------------- queries

_COMMENT_FIELDS = "id url body createdAt authorAssociation author { login }"

_QUESTION_FIELDS = f"""
  id number title url body createdAt closed closedAt answerChosenAt
  author {{ login }}
  category {{ name }}
  answer {{ {_COMMENT_FIELDS} }}
  comments(last: $comments) {{ nodes {{ {_COMMENT_FIELDS} }} }}
"""

_CATEGORIES_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    id
    discussionCategories(first: 50) { nodes { id name slug isAnswerable } }
  }
}
"""

_QUESTIONS_QUERY = f"""
query($owner: String!, $name: String!, $category: ID!, $states: [DiscussionState!],
      $first: Int!, $after: String, $comments: Int!) {{
  repository(owner: $owner, name: $name) {{
    discussions(categoryId: $category, states: $states, first: $first, after: $after,
                orderBy: {{field: CREATED_AT, direction: DESC}}) {{
      pageInfo {{ hasNextPage endCursor }}
      nodes {{ {_QUESTION_FIELDS} }}
    }}
  }}
}}
"""

_QUESTION_QUERY = f"""
query($owner: String!, $name: String!, $number: Int!, $comments: Int!) {{
  repository(owner: $owner, name: $name) {{
    discussion(number: $number) {{ {_QUESTION_FIELDS} }}
  }}
}}
"""

_ASK_MUTATION = """
mutation($repo: ID!, $category: ID!, $title: String!, $body: String!) {
  createDiscussion(input: {repositoryId: $repo, categoryId: $category,
                           title: $title, body: $body}) {
    discussion { id number title url }
  }
}
"""

_CLOSE_MUTATION = """
mutation($id: ID!, $reason: DiscussionCloseReason!) {
  closeDiscussion(input: {discussionId: $id, reason: $reason}) {
    discussion { id number url closed closedAt }
  }
}
"""


# ----------------------------------------------------------------------- pure helpers


def _login(node: Optional[dict]) -> Optional[str]:
    return ((node or {}).get("author") or {}).get("login")


def collaborator_reply(comment: dict, question: dict) -> bool:
    """Default ``accept_reply``: a reply by an owner, member or collaborator who is
    not the asker.

    >>> q = {'author': {'login': 'bot'}}
    >>> collaborator_reply({'author': {'login': 'ana'}, 'authorAssociation': 'MEMBER'}, q)
    True
    >>> collaborator_reply({'author': {'login': 'bot'}, 'authorAssociation': 'OWNER'}, q)
    False
    >>> collaborator_reply({'author': {'login': 'zed'}, 'authorAssociation': 'NONE'}, q)
    False
    """
    author = _login(comment)
    return (
        author is not None
        and author != _login(question)
        and comment.get("authorAssociation") in TRUSTED_ASSOCIATIONS
    )


def replies_from(*logins: str) -> AcceptReply:
    """An ``accept_reply`` that accepts replies only from these people.

    >>> accept = replies_from('@ana')
    >>> accept({'author': {'login': 'ana'}}, {'author': {'login': 'bot'}})
    True
    >>> accept({'author': {'login': 'bo'}}, {'author': {'login': 'bot'}})
    False
    """
    wanted = {name.lstrip("@").lower() for name in logins}

    def accept(comment: dict, question: dict) -> bool:
        return (_login(comment) or "").lower() in wanted

    return accept


def _answer_record(comment: dict, source: str) -> dict:
    return {
        "source": source,
        "body": comment.get("body", ""),
        "author": _login(comment),
        "url": comment.get("url"),
        "created_at": comment.get("createdAt"),
        "id": comment.get("id"),
    }


def find_answer(
    question: dict, *, accept_reply: AcceptReply = collaborator_reply
) -> Optional[dict]:
    """The answer to a raw question node, or ``None`` while there is none.

    The marked answer wins; otherwise the latest reply ``accept_reply`` accepts.
    """
    if question.get("answer"):
        return _answer_record(question["answer"], "chosen")
    replies = ((question.get("comments") or {}).get("nodes")) or []
    for comment in reversed(replies):
        if accept_reply(comment, question):
            return _answer_record(comment, "reply")
    return None


def question_status(
    question: dict, *, accept_reply: AcceptReply = collaborator_reply
) -> str:
    """``closed``, ``answered`` or ``unanswered`` (see the module table)."""
    if question.get("closed"):
        return "closed"
    if find_answer(question, accept_reply=accept_reply):
        return "answered"
    return "unanswered"


def mention_line(logins: Iterable[str]) -> str:
    """The line that names whoever should answer (``@`` added where missing)."""
    names = [f"@{name.lstrip('@')}" for name in logins if name.strip("@ ")]
    return f"For {', '.join(names)}:" if names else ""


def question_body(body: str, *, mention: Iterable[str] = ()) -> str:
    """The posted body: the mention line first, so the answerer sees it is theirs.

    >>> question_body('Squash or rebase?', mention=['ana'])
    'For @ana:\\n\\nSquash or rebase?'
    >>> question_body('Squash or rebase?')
    'Squash or rebase?'
    """
    head = mention_line(mention)
    return f"{head}\n\n{body}" if head else body


def _record(question: dict, *, accept_reply: AcceptReply) -> dict:
    return {
        "number": question.get("number"),
        "title": question.get("title"),
        "url": question.get("url"),
        "id": question.get("id"),
        "author": _login(question),
        "created_at": question.get("createdAt"),
        "category": (question.get("category") or {}).get("name"),
        "status": question_status(question, accept_reply=accept_reply),
        "answer": find_answer(question, accept_reply=accept_reply),
        "body": question.get("body", ""),
    }


# ------------------------------------------------------------------------- gh access


def question_category(repo: str, *, category: str = DEFAULT_CATEGORY) -> dict:
    """The repository id and the answerable category questions go to.

    Raises ``ValueError`` naming the categories that exist when *category* is
    missing or not answerable (Discussions off, or no Q&A-format category).
    """
    owner, name = parse_repo_spec(repo)
    data = gh_graphql(_CATEGORIES_QUERY, owner=owner, name=name)
    repository = data.get("repository") or {}
    nodes = (repository.get("discussionCategories") or {}).get("nodes") or []
    wanted = category.strip().lower()
    for node in nodes:
        if wanted in (node["name"].lower(), node["slug"].lower()):
            if not node.get("isAnswerable"):
                raise ValueError(
                    f"{repo}: the {node['name']!r} category is not answerable; "
                    "use a category in GitHub's Question / Answer format."
                )
            return {
                "repository_id": repository["id"],
                "id": node["id"],
                "name": node["name"],
            }
    answerable = [n["name"] for n in nodes if n.get("isAnswerable")]
    hint = (
        f"Answerable categories: {', '.join(answerable)}."
        if answerable
        else "Enable Discussions (Settings > Features) and keep a Q&A category."
    )
    raise ValueError(f"{repo}: no discussion category {category!r}. {hint}")


def ask(
    repo: str,
    title: str,
    body: str,
    *,
    mention: Iterable[str] = (),
    category: str = DEFAULT_CATEGORY,
    title_prefix: str = "",
) -> dict:
    """Open one Discussion for one question; return its ``id``, ``number``, ``url``.

    >>> # ask('owner/repo', 'Squash or rebase for v2?', 'Context...', mention=['ana'])
    """
    target = question_category(repo, category=category)
    data = gh_graphql(
        _ASK_MUTATION,
        repo=target["repository_id"],
        category=target["id"],
        title=f"{title_prefix}{title}",
        body=question_body(body, mention=mention),
    )
    return data["createDiscussion"]["discussion"]


def questions(
    repo: str,
    *,
    category: str = DEFAULT_CATEGORY,
    include_closed: bool = False,
    limit: int = DEFAULT_LIMIT,
    comment_window: int = DEFAULT_COMMENT_WINDOW,
    accept_reply: AcceptReply = collaborator_reply,
) -> Iterator[dict]:
    """The category's questions, newest first, each with its ``status`` and ``answer``.

    >>> # for q in questions('owner/repo'): print(q['status'], q['title'])
    """
    owner, name = parse_repo_spec(repo)
    category_id = question_category(repo, category=category)["id"]
    states = None if include_closed else ["OPEN"]
    after, yielded = None, 0
    while yielded < limit:
        data = gh_graphql(
            _QUESTIONS_QUERY,
            owner=owner,
            name=name,
            category=category_id,
            states=states,
            first=min(_PAGE_SIZE, limit - yielded),
            after=after,
            comments=comment_window,
        )
        page = (data.get("repository") or {}).get("discussions") or {}
        for node in page.get("nodes") or []:
            if yielded >= limit:
                return
            yield _record(node, accept_reply=accept_reply)
            yielded += 1
        info = page.get("pageInfo") or {}
        if not info.get("hasNextPage"):
            return
        after = info.get("endCursor")


def unanswered(repo: str, **kwargs) -> Iterator[dict]:
    """Open questions nobody has answered yet (keywords as :func:`questions`)."""
    return (q for q in questions(repo, **kwargs) if q["status"] == "unanswered")


def answered(repo: str, **kwargs) -> Iterator[dict]:
    """Open questions that have an answer: act on each, then :func:`close` it."""
    return (q for q in questions(repo, **kwargs) if q["status"] == "answered")


def question(
    repo: str,
    number: int,
    *,
    comment_window: int = DEFAULT_COMMENT_WINDOW,
    accept_reply: AcceptReply = collaborator_reply,
) -> dict:
    """One question by number, with its ``status`` and ``answer``."""
    owner, name = parse_repo_spec(repo)
    data = gh_graphql(
        _QUESTION_QUERY,
        owner=owner,
        name=name,
        number=int(number),
        comments=comment_window,
    )
    node = (data.get("repository") or {}).get("discussion")
    if node is None:
        raise LookupError(f"{repo}: no discussion #{number}")
    return _record(node, accept_reply=accept_reply)


def answer(repo: str, number: int, **kwargs) -> Optional[dict]:
    """The answer to question *number*, or ``None`` while there is none."""
    return question(repo, number, **kwargs)["answer"]


def close(repo: str, number: int, *, reason: str = "RESOLVED") -> dict:
    """Close question *number* (``RESOLVED``, ``OUTDATED`` or ``DUPLICATE``)."""
    reason = reason.strip().upper()
    if reason not in CLOSE_REASONS:
        raise ValueError(f"reason must be one of {', '.join(CLOSE_REASONS)}")
    discussion_id = question(repo, number, comment_window=1)["id"]
    data = gh_graphql(_CLOSE_MUTATION, id=discussion_id, reason=reason)
    return data["closeDiscussion"]["discussion"]
