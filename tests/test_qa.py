"""Tests for ge.qa (Q&A via GitHub Discussions), against recorded GraphQL replies.

``questions_page.json`` and ``categories.json`` are real ``gh api graphql`` replies
to ge.qa's own queries (a public repository, logins, titles and bodies replaced);
the other fixtures are built in the same shape. Nothing here talks to GitHub.
"""

import json
from pathlib import Path

import pytest

from ge import qa

FIXTURES = Path(__file__).parent / "fixtures" / "qa"


def _fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


class FakeGh:
    """Stands in for ``gh_graphql``: answers by query, records every call."""

    def __init__(self, *, pages=("questions_page", "questions_page2")):
        self.calls = []
        self._pages = list(pages)

    def __call__(self, query, **variables):
        self.calls.append((query, variables))
        if "discussionCategories" in query:
            return _fixture("categories")
        if "createDiscussion" in query:
            return _fixture("create_discussion")
        if "closeDiscussion" in query:
            return _fixture("close_discussion")
        if "discussion(number" in query:
            return _fixture("question_9001")
        if "discussions(" in query:
            return _fixture(self._pages.pop(0))
        raise AssertionError(f"unexpected query: {query[:80]}")

    def variables(self, marker):
        return [v for q, v in self.calls if marker in q]


@pytest.fixture
def gh(monkeypatch):
    fake = FakeGh()
    monkeypatch.setattr(qa, "gh_graphql", fake)
    return fake


class TestCategory:
    def test_finds_the_answerable_category(self, gh):
        target = qa.question_category("octo/demo")
        assert target["name"] == "Q&A"
        assert target["repository_id"] and target["id"]

    def test_match_is_by_name_or_slug_ignoring_case(self, gh):
        assert qa.question_category("octo/demo", category="q-a")["name"] == "Q&A"

    def test_non_answerable_category_is_refused(self, gh):
        with pytest.raises(ValueError, match="not answerable"):
            qa.question_category("octo/demo", category="General")

    def test_missing_category_names_the_answerable_ones(self, gh):
        with pytest.raises(ValueError, match="Answerable categories: Q&A"):
            qa.question_category("octo/demo", category="Help")


class TestQuestions:
    def test_pages_until_github_says_stop(self, gh):
        found = list(qa.questions("octo/demo", include_closed=True))
        assert [q["number"] for q in found] == [15255, 15038, 14975, 9001, 9000]
        pages = gh.variables("discussions(")
        assert [p["after"] for p in pages] == [
            None,
            "Y3Vyc29yOnYyOpK0MjAyNi0xMS0wNlQyMzoxMzo1NFrOAKuX6Q==",
        ]

    def test_limit_stops_paging_and_sizes_the_page(self, gh):
        found = list(qa.questions("octo/demo", limit=2))
        assert len(found) == 2
        (page,) = gh.variables("discussions(")
        assert page["first"] == 2

    def test_open_only_by_default(self, gh):
        list(qa.questions("octo/demo"))
        assert gh.variables("discussions(")[0]["states"] == ["OPEN"]

    def test_include_closed_sends_no_state_filter(self, gh):
        list(qa.questions("octo/demo", include_closed=True))
        assert gh.variables("discussions(")[0]["states"] is None

    def test_statuses_from_the_recorded_page(self, gh):
        by_number = {
            q["number"]: q for q in qa.questions("octo/demo", include_closed=True)
        }
        # A marked answer, even from a non-member: the asker chose it.
        assert by_number[15255]["status"] == "answered"
        assert by_number[15255]["answer"]["source"] == "chosen"
        # No comments at all.
        assert by_number[15038]["status"] == "unanswered"
        # Three replies, none from a member, owner or collaborator.
        assert by_number[14975]["status"] == "unanswered"
        assert by_number[14975]["answer"] is None
        assert by_number[9000]["status"] == "closed"

    def test_member_reply_is_the_answer_and_asker_and_outsider_are_not(self, gh):
        q = {q["number"]: q for q in qa.questions("octo/demo")}[9001]
        assert q["status"] == "answered"
        assert q["answer"]["source"] == "reply"
        assert q["answer"]["author"] == "ana"
        assert q["answer"]["body"] == "Rebase, please."

    def test_accept_reply_is_a_seam(self, gh):
        accept = qa.replies_from("outsider")
        q = {q["number"]: q for q in qa.questions("octo/demo", accept_reply=accept)}
        assert q[9001]["answer"]["body"] == "I would squash."
        assert q[14975]["status"] == "unanswered"

    def test_unanswered_and_answered_split_the_open_ones(self, gh):
        assert [q["number"] for q in qa.unanswered("octo/demo")] == [15038, 14975]

    def test_answered(self, monkeypatch):
        monkeypatch.setattr(qa, "gh_graphql", FakeGh())
        assert [q["number"] for q in qa.answered("octo/demo")] == [15255, 9001]


class TestOneQuestion:
    def test_answer_by_number(self, gh):
        got = qa.answer("octo/demo", 9001)
        assert (got["source"], got["author"]) == ("reply", "ana")
        assert gh.variables("discussion(number")[0]["number"] == 9001

    def test_missing_discussion_raises(self, monkeypatch):
        monkeypatch.setattr(
            qa, "gh_graphql", lambda q, **v: {"repository": {"discussion": None}}
        )
        with pytest.raises(LookupError, match="no discussion #7"):
            qa.question("octo/demo", 7)


class TestAsk:
    def test_ask_posts_to_the_answerable_category_with_the_mention_first(self, gh):
        out = qa.ask(
            "octo/demo", "Squash or rebase for v2?", "Context.", mention=["ana"]
        )
        assert out["number"] == 9002
        (sent,) = gh.variables("createDiscussion")
        target = qa.question_category("octo/demo")
        assert sent["category"] == target["id"]
        assert sent["repo"] == target["repository_id"]
        assert sent["body"] == "For @ana:\n\nContext."
        assert sent["title"] == "Squash or rebase for v2?"

    def test_title_prefix(self, gh):
        qa.ask("octo/demo", "Which?", "b", title_prefix="[agent] ")
        assert gh.variables("createDiscussion")[0]["title"] == "[agent] Which?"

    def test_ask_refuses_before_posting_when_the_category_is_wrong(self, gh):
        with pytest.raises(ValueError):
            qa.ask("octo/demo", "t", "b", category="General")
        assert gh.variables("createDiscussion") == []


class TestClose:
    def test_close_resolves_the_node_id_then_closes(self, gh):
        out = qa.close("octo/demo", 9001)
        assert out["closed"] is True
        (sent,) = gh.variables("closeDiscussion")
        assert sent == {"id": "D_kwDOsynthA", "reason": "RESOLVED"}

    def test_reason_is_checked_before_any_call(self, gh):
        with pytest.raises(ValueError, match="RESOLVED, OUTDATED, DUPLICATE"):
            qa.close("octo/demo", 9001, reason="done")
        assert gh.calls == []

    def test_reason_case_is_ignored(self, gh):
        qa.close("octo/demo", 9001, reason="outdated")
        assert gh.variables("closeDiscussion")[0]["reason"] == "OUTDATED"


class TestPure:
    def test_marked_answer_wins_over_a_later_member_reply(self):
        q = _fixture("question_9001")["repository"]["discussion"]
        q = {**q, "answer": q["comments"]["nodes"][1]}
        assert qa.find_answer(q)["body"] == "I would squash."
        assert qa.find_answer(q)["source"] == "chosen"

    def test_closed_wins_over_answered(self):
        q = {**_fixture("question_9001")["repository"]["discussion"], "closed": True}
        assert qa.question_status(q) == "closed"

    def test_empty_mentions_add_nothing(self):
        assert qa.question_body("b", mention=["", "@"]) == "b"


def test_gh_graphql_raises_on_errors(monkeypatch):
    from ge import util

    monkeypatch.setattr(
        util, "gh_api", lambda *a, **k: {"errors": [{"message": "nope"}]}
    )
    with pytest.raises(RuntimeError, match="nope"):
        util.gh_graphql("query { viewer { login } }")


def test_gh_graphql_sends_variables_as_a_json_body(monkeypatch):
    from ge import util

    seen = {}

    def fake(endpoint, **kwargs):
        seen.update(endpoint=endpoint, **kwargs)
        return {"data": {"ok": 1}}

    monkeypatch.setattr(util, "gh_api", fake)
    assert util.gh_graphql("q", n=3, xs=None) == {"ok": 1}
    assert seen["endpoint"] == "graphql"
    assert seen["body"] == {"query": "q", "variables": {"n": 3, "xs": None}}


class TestCli:
    def test_qa_list_filters_by_status(self, gh, capsys):
        from ge.__main__ import qa_list

        qa_list("octo/demo", status="answered")
        rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
        assert [r["number"] for r in rows] == [15255, 9001]

    def test_qa_list_all_includes_closed(self, gh, capsys):
        from ge.__main__ import qa_list

        qa_list("octo/demo", status="all")
        rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
        assert rows[-1]["status"] == "closed"

    def test_qa_list_rejects_an_unknown_status(self, gh):
        from ge.__main__ import qa_list

        with pytest.raises(SystemExit, match="answered, open, unanswered"):
            qa_list("octo/demo", status="done")

    def test_qa_ask_splits_mentions_and_reads_a_body_file(self, gh, tmp_path, capsys):
        from ge.__main__ import qa_ask

        body = tmp_path / "q.md"
        body.write_text("Context.")
        qa_ask("octo/demo", "Which?", body_file=str(body), mention="ana, @bo")
        assert json.loads(capsys.readouterr().out)["number"] == 9002
        assert (
            gh.variables("createDiscussion")[0]["body"] == "For @ana, @bo:\n\nContext."
        )
