"""``ge.prepare`` finds out what a number is. GitHub's answers are scripted."""

import pytest

import ge

NOT_FOUND = RuntimeError("gh api repos/o/r/issues/5 failed: gh: Not Found (HTTP 404)")
NO_DISCUSSION = RuntimeError(
    "Failed to get discussion: gh: Could not resolve to a Discussion with the number of 5."
)


@pytest.fixture
def github(monkeypatch):
    """What GitHub answers (a value, or an error to raise), and what was asked."""
    answers = {"issue": NOT_FOUND, "pr": NOT_FOUND, "discussion": NO_DISCUSSION, "asked": []}

    def ask(what):
        def fetch(repo, number):
            answers["asked"].append(what)
            if isinstance(answers[what], Exception):
                raise answers[what]
            return answers[what]

        return fetch

    monkeypatch.setattr(ge, "get_issue", ask("issue"))
    monkeypatch.setattr(ge, "get_discussion", ask("discussion"))
    monkeypatch.setattr(ge, "get_pr", ask("pr"))
    for kind in ("issue", "pr", "discussion"):
        monkeypatch.setattr(
            ge, f"prepare_{kind}", lambda repo, number, *, _kind=kind, **kw: (_kind, repo, number)
        )
    return answers


def test_a_discussion_number_is_recognised(github):
    github["discussion"] = {"title": "t"}
    assert ge.prepare("o/r", 5) == ("discussion", "o/r", 5)


def test_an_issue_and_a_pr_are_told_apart_without_asking_for_a_discussion(github):
    github["issue"] = {"title": "t"}
    assert ge.prepare("o/r", 5)[0] == "issue"
    github["issue"] = {"title": "t", "pull_request": {"url": "u"}}
    assert ge.prepare("o/r", 5)[0] == "pr"
    assert github["asked"] == ["issue", "issue"]


def test_an_issue_converted_to_a_discussion_is_a_discussion(github):
    github["issue"] = RuntimeError("gh api failed: gh: This issue was deleted (HTTP 410)")
    github["discussion"] = {"title": "t"}
    assert ge.prepare("o/r", 5)[0] == "discussion"


def test_a_pr_where_issues_are_disabled(github):
    github["issue"] = RuntimeError("gh: Issues are disabled for this repo (HTTP 410)")
    github["pr"] = {"title": "t"}
    assert ge.prepare("o/r", 5)[0] == "pr"
    assert "discussion" not in github["asked"]


def test_an_issues_url_with_a_number_may_be_a_pr(github):
    github["issue"] = {"title": "t", "pull_request": {"url": "u"}}
    assert ge.prepare("https://github.com/o/r/issues/5", 5)[0] == "pr"
    assert ge.prepare("https://github.com/o/r/issues/5")[0] == "issue"  # as before


@pytest.mark.parametrize(
    "path, kind, number",
    [
        ("issues", "issue", None),
        *[(p, k, n) for p, k in [("pull", "pr"), ("discussions", "discussion")] for n in (None, 5, "5")],
    ],
)
def test_a_url_says_the_kind_so_github_is_not_asked(github, path, kind, number):
    assert ge.prepare(f"https://github.com/o/r/{path}/5", number)[0] == kind
    assert github["asked"] == []


@pytest.mark.parametrize(
    "error",
    [
        RuntimeError("gh api failed: gh: API rate limit exceeded (HTTP 403)"),
        RuntimeError("gh api failed: error connecting to api.github.com"),
        FileNotFoundError("gh"),
    ],
)
def test_another_error_is_raised_as_it_is(github, error):
    github["issue"] = error
    with pytest.raises(type(error)) as caught:
        ge.prepare("o/r", 5)
    assert caught.value is error


def test_an_error_while_asking_for_the_discussion_is_raised(github):
    github["discussion"] = RuntimeError("Failed to get discussion: HTTP 502")
    with pytest.raises(RuntimeError, match="502"):
        ge.prepare("o/r", 5)


@pytest.mark.parametrize("answer", [NO_DISCUSSION, None])
def test_a_number_that_is_nothing_says_not_found(github, answer):
    github["discussion"] = answer
    with pytest.raises(RuntimeError, match="HTTP 404"):
        ge.prepare("o/r", 5)
