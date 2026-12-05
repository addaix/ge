"""Tests for ge.qa (Q&A via GitHub Discussions), against recorded GraphQL replies.

``questions_page.json``, ``categories.json`` and ``not_found.json`` are real
``gh api graphql`` replies to ge.qa's own queries (a public repository; logins,
titles and bodies replaced); the other fixtures are built in the same shape.
Nothing here talks to GitHub.
"""

import json
import subprocess
from pathlib import Path

import pytest

from ge import qa, util

FIXTURES = Path(__file__).parent / "fixtures" / "qa"
PAGE1_CURSOR = json.loads((FIXTURES / "questions_page.json").read_text())["repository"][
    "discussions"
]["pageInfo"]["endCursor"]


def _fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


class FakeGh:
    """Stands in for ``gh_graphql``: answers by query, records every call."""

    def __init__(self, *, pages=("questions_page", "questions_page2")):
        self.calls = []
        self.envs = []
        self._pages = list(pages)

    def __call__(self, query, *, process_env=None, **variables):
        self.calls.append((query, variables))
        self.envs.append(process_env)
        if "discussionCategories" in query:
            return _fixture("categories")
        if "createDiscussion" in query:
            return _fixture("create_discussion")
        if "closeDiscussion" in query:
            return _fixture("close_discussion")
        if "discussion(number" in query:
            return _fixture("question_9001")
        if "discussions(" in query:
            page = self._pages.pop(0) if self._pages else "questions_page"
            return _fixture(page)
        raise AssertionError(f"unexpected query: {query[:80]}")

    def variables(self, marker):
        return [v for q, v in self.calls if marker in q]


@pytest.fixture
def gh(monkeypatch):
    fake = FakeGh()
    monkeypatch.setattr(qa, "gh_graphql", fake)
    return fake


def _by_number(items):
    return {q["number"]: q for q in items}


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
        assert [q["number"] for q in found] == [15255, 15038, 14975, 9003, 9001, 9000]
        pages = gh.variables("discussions(")
        assert [p["after"] for p in pages] == [None, PAGE1_CURSOR]

    def test_limit_stops_paging_and_sizes_the_page(self, gh):
        found = list(qa.questions("octo/demo", limit=2))
        assert len(found) == 2
        (page,) = gh.variables("discussions(")
        assert page["first"] == 2

    def test_limit_counts_what_is_returned_after_the_status_filter(self, gh):
        found = list(qa.questions("octo/demo", status="answered", limit=2))
        # 15255 on page 1, 9001 only on page 2: both pages were read.
        assert [q["number"] for q in found] == [15255, 9001]
        assert len(gh.variables("discussions(")) == 2

    def test_unknown_status_is_refused_before_any_call(self, gh):
        with pytest.raises(ValueError, match="unanswered, answered, closed"):
            list(qa.questions("octo/demo", status="done"))
        assert gh.calls == []

    def test_open_only_by_default(self, gh):
        list(qa.questions("octo/demo"))
        assert gh.variables("discussions(")[0]["states"] == ["OPEN"]

    def test_include_closed_sends_no_state_filter(self, gh):
        list(qa.questions("octo/demo", include_closed=True))
        assert gh.variables("discussions(")[0]["states"] is None

    def test_status_closed_reads_closed_ones(self, gh):
        assert [q["number"] for q in qa.questions("octo/demo", status="closed")] == [
            9000
        ]
        assert gh.variables("discussions(")[0]["states"] is None

    def test_windows_are_sent(self, gh):
        list(qa.questions("octo/demo", limit=1, comment_window=5, reply_window=3))
        page = gh.variables("discussions(")[0]
        assert (page["comments"], page["replies"]) == (5, 3)

    def test_statuses_from_the_recorded_page(self, gh):
        by_number = _by_number(qa.questions("octo/demo", include_closed=True))
        # A marked answer, even from a non-member: the asker chose it.
        assert by_number[15255]["status"] == "answered"
        assert by_number[15255]["answer"]["source"] == "chosen"
        # No comments at all.
        assert by_number[15038]["status"] == "unanswered"
        # Three replies, none from a member, owner or collaborator.
        assert by_number[14975]["status"] == "unanswered"
        assert by_number[14975]["answer"] is None
        assert by_number[9000]["status"] == "closed"

    def test_a_threaded_member_reply_is_the_answer(self, gh):
        q = _by_number(qa.questions("octo/demo"))[9001]
        assert q["status"] == "answered"
        assert q["answer"]["source"] == "reply"
        assert (q["answer"]["author"], q["answer"]["body"]) == (
            "ana",
            "Rebase, please.",
        )

    def test_the_asker_replying_after_an_answer_hands_the_ball_back(self, gh):
        q = _by_number(qa.questions("octo/demo"))[9003]
        assert q["status"] == "unanswered"
        assert q["answer"] is None

    def test_accept_reply_is_a_seam(self, gh):
        accept = qa.replies_from("outsider")
        by_number = _by_number(qa.questions("octo/demo", accept_reply=accept))
        assert by_number[9001]["answer"]["body"] == "I would squash."
        assert by_number[14975]["status"] == "unanswered"

    def test_unanswered(self, gh):
        assert [q["number"] for q in qa.unanswered("octo/demo")] == [15038, 14975, 9003]

    def test_answered(self, gh):
        assert [q["number"] for q in qa.answered("octo/demo")] == [15255, 9001]


class TestOneQuestion:
    def test_answer_by_number(self, gh):
        got = qa.answer("octo/demo", 9001)
        assert (got["source"], got["author"]) == ("reply", "ana")
        sent = gh.variables("discussion(number")[0]
        assert sent["number"] == 9001 and sent["replies"] == qa.DEFAULT_REPLY_WINDOW

    def test_missing_discussion_is_a_lookup_error(self, monkeypatch):
        """gh exits 1 on GitHub's NOT_FOUND reply; its JSON still says what happened."""
        reply = (FIXTURES / "not_found.json").read_text()
        monkeypatch.setattr(util, "_check_gh", lambda: None)
        monkeypatch.setattr(
            util.subprocess,
            "run",
            lambda *a, **k: subprocess.CompletedProcess(a, 1, reply, "gh: not found"),
        )
        with pytest.raises(LookupError, match="Could not resolve to a Discussion"):
            qa.question("octo/demo", 1)


class TestAsk:
    def test_ask_posts_to_the_answerable_category_with_the_mention_first(self, gh):
        out = qa.ask(
            "octo/demo", "Squash or rebase, again?", "Context.", mention=["ana"]
        )
        assert out == {
            **_fixture("create_discussion")["createDiscussion"]["discussion"],
            "reused": False,
        }
        (sent,) = gh.variables("createDiscussion")
        target = qa.question_category("octo/demo")
        assert sent["category"] == target["id"]
        assert sent["repo"] == target["repository_id"]
        assert sent["body"] == "For @ana:\n\nContext."
        assert sent["title"] == "Squash or rebase, again?"

    def test_an_open_question_with_the_same_title_is_reused(self, gh):
        out = qa.ask("octo/demo", "Squash or rebase for v2?", "Context.")
        assert (out["number"], out["reused"]) == (9001, True)
        assert gh.variables("createDiscussion") == []

    def test_reuse_can_be_turned_off(self, gh):
        out = qa.ask("octo/demo", "Squash or rebase for v2?", "Context.", reuse=False)
        assert out["reused"] is False
        assert len(gh.variables("createDiscussion")) == 1

    def test_title_prefix(self, gh):
        qa.ask("octo/demo", "Which?", "b", title_prefix="[agent] ")
        assert gh.variables("createDiscussion")[0]["title"] == "[agent] Which?"

    def test_empty_body_is_refused_before_any_call(self, gh):
        with pytest.raises(ValueError, match="title and a body"):
            qa.ask("octo/demo", "Which?", "  ")
        assert gh.calls == []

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


def _comment(login, assoc, when, body="x"):
    return {
        "author": {"login": login},
        "authorAssociation": assoc,
        "createdAt": when,
        "body": body,
    }


class TestPure:
    def test_marked_answer_wins_over_a_later_member_reply(self):
        q = _fixture("question_9001")["repository"]["discussion"]
        q = {**q, "answer": q["comments"]["nodes"][1]}
        assert qa.find_answer(q)["body"] == "I would squash."
        assert qa.find_answer(q)["source"] == "chosen"

    def test_a_newest_outsider_reply_is_skipped_for_an_older_member_reply(self):
        q = {
            "author": {"login": "bot"},
            "comments": {
                "nodes": [
                    _comment("ana", "MEMBER", "1", "Use B."),
                    _comment("zed", "NONE", "2", "Use C."),
                ]
            },
        }
        assert qa.find_answer(q)["body"] == "Use B."

    def test_a_deleted_user_never_answers(self):
        q = {
            "author": {"login": "bot"},
            "comments": {
                "nodes": [
                    {"author": None, "authorAssociation": "MEMBER", "createdAt": "1"}
                ]
            },
        }
        assert qa.find_answer(q) is None
        assert qa.find_answer(q, accept_reply=qa.replies_from("", "@")) is None

    def test_asking_yourself_needs_a_marked_answer(self):
        """Asker and answerer on one account: the default accepts no reply."""
        q = {
            "author": {"login": "me"},
            "comments": {"nodes": [_comment("me", "OWNER", "1")]},
        }
        assert qa.question_status(q) == "unanswered"
        assert (
            qa.question_status({**q, "answer": _comment("me", "OWNER", "1")})
            == "answered"
        )

    def test_closed_wins_over_answered(self):
        q = {**_fixture("question_9001")["repository"]["discussion"], "closed": True}
        assert qa.question_status(q) == "closed"

    def test_empty_mentions_add_nothing(self):
        assert qa.question_body("b", mention=["", "@"]) == "b"


class TestGhGraphql:
    def _run(self, monkeypatch, rc, stdout, stderr=""):
        seen = {}

        def fake(cmd, **kwargs):
            seen.update(cmd=cmd, **kwargs)
            return subprocess.CompletedProcess(cmd, rc, stdout, stderr)

        monkeypatch.setattr(util, "_check_gh", lambda: None)
        monkeypatch.setattr(util.subprocess, "run", fake)
        return seen

    def test_sends_variables_as_a_json_body(self, monkeypatch):
        seen = self._run(monkeypatch, 0, '{"data": {"ok": 1}}')
        assert util.gh_graphql("q", n=3, xs=None) == {"ok": 1}
        assert seen["cmd"] == ["gh", "api", "graphql", "--input", "-"]
        assert json.loads(seen["input"]) == {
            "query": "q",
            "variables": {"n": 3, "xs": None},
        }

    def test_other_errors_are_graphql_errors_not_lookups(self, monkeypatch):
        reply = '{"errors": [{"type": "FORBIDDEN", "message": "nope"}]}'
        self._run(monkeypatch, 1, reply)
        with pytest.raises(util.GraphQLError, match="nope") as info:
            util.gh_graphql("q")
        assert not isinstance(info.value, LookupError)

    def test_not_found_keeps_the_partial_data(self, monkeypatch):
        self._run(monkeypatch, 1, (FIXTURES / "not_found.json").read_text())
        with pytest.raises(util.GraphQLNotFound) as info:
            util.gh_graphql("q")
        assert info.value.data == {"repository": {"discussion": None}}

    def test_a_non_json_failure_says_what_gh_said(self, monkeypatch):
        self._run(monkeypatch, 1, "", "gh: To get started, please run: gh auth login")
        with pytest.raises(RuntimeError, match="gh auth login"):
            util.gh_graphql("q")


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

        with pytest.raises(SystemExit, match="all, answered, closed, open, unanswered"):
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

    def test_qa_ask_refuses_body_and_body_file_together(self, gh, tmp_path):
        from ge.__main__ import qa_ask

        with pytest.raises(SystemExit, match="not both"):
            qa_ask("octo/demo", "Which?", body="a", body_file=str(tmp_path / "q.md"))

    def test_qa_ask_without_a_body_exits_cleanly(self, gh):
        from ge.__main__ import qa_ask

        with pytest.raises(SystemExit, match="title and a body"):
            qa_ask("octo/demo", "Which?")

    def test_qa_close_bad_reason_exits_cleanly(self, gh):
        from ge.__main__ import qa_close

        with pytest.raises(SystemExit, match="reason must be one of"):
            qa_close("octo/demo", 9001, reason="done")


def test_cli_ask_again_flag_turns_reuse_off(gh, capsys):
    import cw

    from ge.__main__ import _cli_commands, qa_ask

    parser = cw.mk_parser(_cli_commands)
    assert parser.parse_args(["qa-ask", "o/r", "t"]).ask_again is False
    assert parser.parse_args(["qa-ask", "o/r", "t", "--ask-again"]).ask_again is True
    qa_ask("octo/demo", "Squash or rebase for v2?", body="b", ask_again=True)
    assert json.loads(capsys.readouterr().out)["reused"] is False
