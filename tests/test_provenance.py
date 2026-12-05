"""Tests for ge.provenance (who an AI-authored post is signed as) and its call sites."""

import subprocess

import pytest

from ge import provenance as pv
from ge import qa, util
from ge.provenance import ProvenanceSettings

FOOTER = ProvenanceSettings(mode="footer")
TOKEN = ProvenanceSettings(mode="token")


@pytest.fixture
def mode(monkeypatch):
    """Set GE_POST_PROVENANCE for one test (unset by default)."""
    monkeypatch.delenv(pv.MODE_ENV, raising=False)
    monkeypatch.delenv(pv.TOKEN_ENV, raising=False)

    def set_mode(value, *, token=None):
        monkeypatch.setenv(pv.MODE_ENV, value)
        if token is not None:
            monkeypatch.setenv(pv.TOKEN_ENV, token)

    return set_mode


class TestSettings:
    def test_default_is_operator_so_nothing_changes(self, mode):
        assert pv.settings_from_env().mode == "operator"
        assert pv.sign("b") == "b"
        assert pv.gh_env() is None

    def test_unknown_mode_names_the_valid_ones(self):
        with pytest.raises(ValueError, match="operator, footer, token"):
            pv.settings_from_env({pv.MODE_ENV: "bot"})

    def test_unknown_post_class_is_refused(self):
        with pytest.raises(ValueError, match="relayed, ai"):
            pv.sign("b", post_class="human", settings=FOOTER)


class TestSign:
    def test_footer_adds_the_footer_and_the_marker(self):
        out = pv.sign("Squash or rebase?\n", settings=FOOTER)
        assert out == f"Squash or rebase?\n\n{pv.DEFAULT_FOOTER}\n{pv.AI_MARKER}"

    def test_token_mode_adds_only_the_invisible_marker(self):
        assert pv.sign("b", settings=TOKEN) == f"b\n\n{pv.AI_MARKER}"

    def test_relayed_posts_are_never_signed(self):
        assert pv.sign("b", post_class="relayed", settings=FOOTER) == "b"
        assert pv.gh_env(post_class="relayed", settings=TOKEN) is None

    def test_signing_twice_signs_once(self):
        once = pv.sign("b", settings=FOOTER)
        assert pv.sign(once, settings=FOOTER) == once

    def test_unsign_round_trips(self):
        for s in (FOOTER, TOKEN):
            assert pv.unsign(pv.sign("a\n\nb", settings=s)) == "a\n\nb"
        assert pv.unsign("plain") == "plain"

    def test_custom_footer(self):
        s = ProvenanceSettings(mode="footer", footer="-- the bot")
        signed = pv.sign("b", settings=s)
        assert signed.startswith("b\n\n-- the bot\n")
        assert pv.unsign(signed, settings=s) == "b"


class TestGhEnv:
    def test_token_mode_sets_gh_token_from_the_ai_token(self):
        env = pv.gh_env(settings=TOKEN, environ={"PATH": "/bin", pv.TOKEN_ENV: " t0k "})
        assert env == {"PATH": "/bin", pv.TOKEN_ENV: " t0k ", "GH_TOKEN": "t0k"}

    def test_token_mode_without_a_token_says_where_to_put_it(self):
        with pytest.raises(EnvironmentError, match=pv.TOKEN_ENV):
            pv.gh_env(settings=TOKEN, environ={})

    def test_footer_mode_keeps_the_operator_login(self):
        assert pv.gh_env(settings=FOOTER, environ={pv.TOKEN_ENV: "t"}) is None


class TestUtilEnv:
    def _capture(self, monkeypatch, stdout):
        seen = []

        def fake(cmd, **kwargs):
            seen.append(kwargs)
            return subprocess.CompletedProcess(cmd, 0, stdout, "")

        monkeypatch.setattr(util, "_check_gh", lambda: None)
        monkeypatch.setattr(util.subprocess, "run", fake)
        return seen

    def test_default_call_passes_no_env(self, monkeypatch):
        seen = self._capture(monkeypatch, '{"data": {}}')
        util.gh_graphql("q")
        util.gh_api("x")
        assert all("env" not in kw for kw in seen)

    def test_env_reaches_gh(self, monkeypatch):
        seen = self._capture(monkeypatch, '{"data": {}}')
        util.gh_graphql("q", env={"GH_TOKEN": "t"})
        util.gh_api("x", env={"GH_TOKEN": "t"})
        assert [kw["env"] for kw in seen] == [{"GH_TOKEN": "t"}] * 2


class _FakeGh:
    def __init__(self):
        self.calls = []

    def __call__(self, query, *, env=None, **variables):
        self.calls.append((query, variables, env))
        if "discussionCategories" in query:
            return {
                "repository": {
                    "id": "R1",
                    "discussionCategories": {
                        "nodes": [
                            {
                                "id": "C1",
                                "name": "Q&A",
                                "slug": "q-a",
                                "isAnswerable": True,
                            }
                        ]
                    },
                }
            }
        if "createDiscussion" in query:
            return {
                "createDiscussion": {
                    "discussion": {"id": "D", "number": 1, "title": "t", "url": "u"}
                }
            }
        raise AssertionError(query[:60])


class TestQa:
    def test_ask_signs_the_question_in_footer_mode(self, mode, monkeypatch):
        mode("footer")
        fake = _FakeGh()
        monkeypatch.setattr(qa, "gh_graphql", fake)
        qa.ask("o/r", "t", "Which?", reuse=False)
        (_, variables, env) = [c for c in fake.calls if "createDiscussion" in c[0]][0]
        assert pv.is_ai_post(variables["body"])
        assert env is None

    def test_ask_posts_with_the_ai_token_in_token_mode(self, mode, monkeypatch):
        mode("token", token="t0k")
        fake = _FakeGh()
        monkeypatch.setattr(qa, "gh_graphql", fake)
        qa.ask("o/r", "t", "Which?", reuse=False)
        (_, _, env) = [c for c in fake.calls if "createDiscussion" in c[0]][0]
        assert env["GH_TOKEN"] == "t0k"

    def test_default_mode_posts_exactly_as_before(self, mode, monkeypatch):
        fake = _FakeGh()
        monkeypatch.setattr(qa, "gh_graphql", fake)
        qa.ask("o/r", "t", "Which?", mention=["ana"], reuse=False)
        (_, variables, env) = [c for c in fake.calls if "createDiscussion" in c[0]][0]
        assert (variables["body"], env) == ("For @ana:\n\nWhich?", None)

    def test_signed_posts_never_answer_so_asking_yourself_works(self):
        """One account for agent and operator: the footer tells them apart."""
        question = {"author": {"login": "me"}}
        mine = {"author": {"login": "me"}, "authorAssociation": "OWNER", "body": "x"}
        agent = {
            "author": {"login": "bot"},
            "authorAssociation": "MEMBER",
            "body": pv.sign("Adding context.", settings=FOOTER),
        }
        person = {
            "author": {"login": "ana"},
            "authorAssociation": "MEMBER",
            "body": "B.",
        }
        assert not qa.collaborator_reply(mine, question)
        assert not qa.collaborator_reply(agent, question)
        assert qa.collaborator_reply(person, question)


class TestDecisionLog:
    def test_decisions_are_signed_and_parse_back_clean(
        self, mode, monkeypatch, tmp_path
    ):
        from ge import memory

        mode("footer")
        posted = {}

        def fake_post(repo, number, body):
            posted["body"] = body
            return {"created_at": "now", "html_url": "u"}

        monkeypatch.setattr(memory, "_post_issue_comment", fake_post)
        log = memory.DecisionLog("o/r", 1, cache_dir=tmp_path)
        log.append("Try X", rationale="because Y", metadata={"k": 1})
        assert pv.is_ai_post(posted["body"])
        summary, rationale, meta = memory._parse_decision_body(posted["body"])
        assert (summary, rationale, meta) == ("Try X", "because Y", {"k": 1})

    def test_post_issue_comment_runs_gh_with_the_ai_token(self, mode, monkeypatch):
        from ge import memory

        mode("token", token="t0k")
        seen = {}

        def fake_run(cmd, **kwargs):
            seen.update(kwargs)
            return subprocess.CompletedProcess(cmd, 0, "{}", "")

        monkeypatch.setattr(memory, "_check_gh", lambda: None)
        monkeypatch.setattr(memory.subprocess, "run", fake_run)
        memory._post_issue_comment("o/r", 1, "b")
        assert seen["env"]["GH_TOKEN"] == "t0k"
