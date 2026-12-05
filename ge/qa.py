"""Q&A via GitHub Discussions: ask a collaborator a question, then act on the answer.

An agent that needs a person's decision asks it as a **Discussion in an answerable
category** (``Q&A`` by default), **one Discussion per question**, mentioning whoever
should answer. The Q&A category gives each question a machine-readable lifecycle,
which a single container thread with one comment per question would not:

=================  ===========================================================
Status             Meaning
=================  ===========================================================
``unanswered``     open, and nothing answers it: no marked answer, and no
                   accepted reply that the asker has not replied to since
``answered``       open, and an answer exists: act on it, :func:`close` it,
                   then say what you did
``closed``         closed (resolved, outdated or duplicate)
=================  ===========================================================

An answer is the comment marked as the answer (``source='chosen'``) or, failing
that, the latest reply that ``accept_reply`` accepts (``source='reply'``), threaded
replies included, as long as the asker has not commented after it. So an answer
that asks something back is ``answered``; once the asker replies, the question is
``unanswered`` again until the person answers that. The default,
:func:`collaborator_reply`, accepts a reply from an owner, member or collaborator of
the repository who is not the asker; pass your own predicate to accept, say, only
replies from the person the question was for. When the asker and the answerer post
from the same account, no reply passes the default: mark the answer.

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

from ge.provenance import (
    ProvenanceSettings,
    gh_env,
    is_ai_post,
    resolve_settings,
    sign,
)
from ge.util import gh_graphql, parse_repo_spec

DEFAULT_CATEGORY = "Q&A"
"""The Discussion category questions go to. It must be *answerable* (GitHub's
"Question / Answer" format), which is what gives a question its answer slot."""

TRUSTED_ASSOCIATIONS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})
"""Author associations whose replies count as answers by default."""

DEFAULT_COMMENT_WINDOW = 20
"""How many of a question's latest top-level comments are read to look for a reply."""

DEFAULT_REPLY_WINDOW = 10
"""How many of each comment's latest threaded replies are read."""

DEFAULT_LIMIT = 50
"""How many questions a listing returns at most (after its status filter)."""

DEFAULT_CLOSE_REASON = "RESOLVED"

CLOSE_REASONS = ("RESOLVED", "OUTDATED", "DUPLICATE")
"""GitHub's ``DiscussionCloseReason`` values."""

QUESTION_STATUSES = ("unanswered", "answered", "closed")
"""What :func:`questions` reports for each question (see the module table)."""

_PAGE_SIZE = 25  # GitHub caps a page at 100; each question brings comments and replies.

AcceptReply = Callable[[dict, dict], bool]
"""``accept_reply(comment, question) -> bool``: does this reply answer the question?"""


# --------------------------------------------------------------------------- queries

_COMMENT_FIELDS = "id url body createdAt authorAssociation author { login }"

_QUESTION_FIELDS = f"""
  id number title url body createdAt closed
  author {{ login }}
  category {{ name }}
  answer {{ {_COMMENT_FIELDS} }}
  comments(last: $comments) {{
    nodes {{ {_COMMENT_FIELDS} replies(last: $replies) {{ nodes {{ {_COMMENT_FIELDS} }} }} }}
  }}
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
      $first: Int!, $after: String, $comments: Int!, $replies: Int!) {{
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
query($owner: String!, $name: String!, $number: Int!, $comments: Int!,
      $replies: Int!) {{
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


def _signed(question: dict) -> bool:
    """Was the question posted with a provenance signature (:mod:`ge.provenance`)?
    Then the agent's posts are told apart by that signature, not by the login, so
    an operator who shares the agent's account can answer it with a plain reply."""
    return is_ai_post(question.get("body"))


def _by_asker(comment: dict, question: dict) -> bool:
    if _signed(question):
        return is_ai_post(comment.get("body"))
    asker = _login(question)
    return asker is not None and _login(comment) == asker


def collaborator_reply(comment: dict, question: dict) -> bool:
    """Default ``accept_reply``: a reply by an owner, member or collaborator who is
    not the asker. For a signed question the asker is the agent's signed posts,
    whatever the account, so the operator's own plain reply counts.

    >>> q = {'author': {'login': 'bot'}}
    >>> collaborator_reply({'author': {'login': 'ana'}, 'authorAssociation': 'MEMBER'}, q)
    True
    >>> collaborator_reply({'author': {'login': 'bot'}, 'authorAssociation': 'OWNER'}, q)
    False
    >>> collaborator_reply({'author': {'login': 'zed'}, 'authorAssociation': 'NONE'}, q)
    False
    """
    return (
        _login(comment) is not None
        and comment.get("authorAssociation") in TRUSTED_ASSOCIATIONS
        and not _by_asker(comment, question)
    )


def replies_from(*logins: str) -> AcceptReply:
    """An ``accept_reply`` that accepts replies only from these people.

    >>> accept = replies_from('@ana')
    >>> accept({'author': {'login': 'ana'}}, {'author': {'login': 'bot'}})
    True
    >>> accept({'author': {'login': 'bo'}}, {'author': {'login': 'bot'}})
    False
    >>> replies_from('@')({'author': None}, {'author': {'login': 'bot'}})
    False
    """
    wanted = {name.strip().lstrip("@").lower() for name in logins} - {""}

    def accept(comment: dict, question: dict) -> bool:
        author = _login(comment)
        return author is not None and author.lower() in wanted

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


def thread(question: dict) -> list[dict]:
    """A raw question's comments and their threaded replies, oldest first.

    >>> q = {'comments': {'nodes': [
    ...     {'createdAt': '1', 'body': 'a', 'replies': {'nodes': [{'createdAt': '3', 'body': 'c'}]}},
    ...     {'createdAt': '2', 'body': 'b'}]}}
    >>> [c['body'] for c in thread(q)]
    ['a', 'b', 'c']
    """
    found = []
    for comment in ((question.get("comments") or {}).get("nodes")) or []:
        found.append(comment)
        found.extend(((comment.get("replies") or {}).get("nodes")) or [])
    return sorted(found, key=lambda c: c.get("createdAt") or "")


def find_answer(
    question: dict, *, accept_reply: AcceptReply = collaborator_reply
) -> Optional[dict]:
    """The answer to a raw question node, or ``None`` while there is none.

    The marked answer wins. Otherwise the latest reply ``accept_reply`` accepts,
    unless the asker has commented after it (the ball is back with the answerer).
    """
    if question.get("answer"):
        return _answer_record(question["answer"], "chosen")
    for comment in reversed(thread(question)):
        if accept_reply(comment, question):
            return _answer_record(comment, "reply")
        if _by_asker(comment, question):
            return None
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


def _mutate(mutation: str, *, provenance: ProvenanceSettings, **variables) -> dict:
    """Every write of this module goes through here, as an AI-originated post
    (:mod:`ge.provenance` decides the identity)."""
    env = gh_env(post_class="ai", settings=provenance)
    return gh_graphql(mutation, process_env=env, **variables)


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
    reuse: bool = True,
    provenance: Optional[ProvenanceSettings] = None,
) -> dict:
    """Open one Discussion for one question; return its ``id``, ``number``, ``url``,
    ``title`` and ``reused``.

    With ``reuse`` (the default), an open question in the category with the same
    title is returned instead of asking again, so an agent that retries after a
    crash does not post the question twice. ``provenance`` overrides the
    ``GE_POST_PROVENANCE`` setting for this post.

    >>> # ask('owner/repo', 'Squash or rebase for v2?', 'Context...', mention=['ana'])
    """
    full_title = f"{title_prefix}{title}"
    if not full_title.strip() or not body.strip():
        raise ValueError("a question needs a title and a body")
    provenance = resolve_settings(provenance)
    target = question_category(repo, category=category)
    if reuse:
        for item in questions(
            repo, category=category, comment_window=1, reply_window=1
        ):
            if item["title"] == full_title:
                keys = ("id", "number", "title", "url")
                return {**{k: item[k] for k in keys}, "reused": True}
    data = _mutate(
        _ASK_MUTATION,
        provenance=provenance,
        repo=target["repository_id"],
        category=target["id"],
        title=full_title,
        body=sign(question_body(body, mention=mention), settings=provenance),
    )
    return {**data["createDiscussion"]["discussion"], "reused": False}


def questions(
    repo: str,
    *,
    category: str = DEFAULT_CATEGORY,
    status: Optional[str] = None,
    include_closed: bool = False,
    limit: int = DEFAULT_LIMIT,
    comment_window: int = DEFAULT_COMMENT_WINDOW,
    reply_window: int = DEFAULT_REPLY_WINDOW,
    accept_reply: AcceptReply = collaborator_reply,
) -> Iterator[dict]:
    """The category's questions, newest first, each with its ``status`` and ``answer``.

    ``status`` (``unanswered``, ``answered`` or ``closed``) keeps only those, and
    ``limit`` counts what is returned, not what is scanned. Closed questions are
    read only with ``include_closed`` (or ``status='closed'``).

    >>> # for q in questions('owner/repo'): print(q['status'], q['title'])
    """
    if status is not None and status not in QUESTION_STATUSES:
        raise ValueError(f"status must be one of {', '.join(QUESTION_STATUSES)}")
    include_closed = include_closed or status == "closed"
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
            first=_PAGE_SIZE if status else min(_PAGE_SIZE, limit - yielded),
            after=after,
            comments=comment_window,
            replies=reply_window,
        )
        page = (data.get("repository") or {}).get("discussions") or {}
        for node in page.get("nodes") or []:
            if yielded >= limit:
                return
            item = _record(node, accept_reply=accept_reply)
            if status is None or item["status"] == status:
                yield item
                yielded += 1
        info = page.get("pageInfo") or {}
        if not info.get("hasNextPage"):
            return
        after = info.get("endCursor")


def unanswered(repo: str, **kwargs) -> Iterator[dict]:
    """Open questions nothing answers yet (keywords as :func:`questions`)."""
    return questions(repo, status="unanswered", **kwargs)


def answered(repo: str, **kwargs) -> Iterator[dict]:
    """Open questions that have an answer: act on each, :func:`close` it, then say
    what you did (closing first means a crash in between never acts twice)."""
    return questions(repo, status="answered", **kwargs)


def question(
    repo: str,
    number: int,
    *,
    comment_window: int = DEFAULT_COMMENT_WINDOW,
    reply_window: int = DEFAULT_REPLY_WINDOW,
    accept_reply: AcceptReply = collaborator_reply,
) -> dict:
    """One question by number, with its ``status`` and ``answer``.

    Raises ``LookupError`` (:class:`ge.util.GraphQLNotFound`) when there is no
    such repository or discussion.
    """
    owner, name = parse_repo_spec(repo)
    data = gh_graphql(
        _QUESTION_QUERY,
        owner=owner,
        name=name,
        number=int(number),
        comments=comment_window,
        replies=reply_window,
    )
    node = (data.get("repository") or {}).get("discussion")
    if node is None:  # GitHub reports NOT_FOUND; kept for a reply without errors
        raise LookupError(f"{repo}: no discussion #{number}")
    return _record(node, accept_reply=accept_reply)


def answer(repo: str, number: int, **kwargs) -> Optional[dict]:
    """The answer to question *number*, or ``None`` while there is none."""
    return question(repo, number, **kwargs)["answer"]


def close(
    repo: str,
    number: int,
    *,
    reason: str = DEFAULT_CLOSE_REASON,
    provenance: Optional[ProvenanceSettings] = None,
) -> dict:
    """Close question *number* (``RESOLVED``, ``OUTDATED`` or ``DUPLICATE``)."""
    reason = reason.strip().upper()
    if reason not in CLOSE_REASONS:
        raise ValueError(f"reason must be one of {', '.join(CLOSE_REASONS)}")
    provenance = resolve_settings(provenance)
    discussion_id = question(repo, number, comment_window=1, reply_window=1)["id"]
    data = _mutate(
        _CLOSE_MUTATION, provenance=provenance, id=discussion_id, reason=reason
    )
    return data["closeDiscussion"]["discussion"]
