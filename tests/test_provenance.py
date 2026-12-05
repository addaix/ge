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

    def test_token_mode_without_a_token_fails_when_resolved(self):
        with pytest.raises(EnvironmentError, match=pv.TOKEN_ENV):
            pv.resolve_settings(TOKEN, environ={})
        assert pv.resolve_settings(TOKEN, environ={pv.TOKEN_ENV: "t"}) is TOKEN


class TestSign:
    def test_footer_signature_is_marker_then_footer(self):
        out = pv.sign("Squash or rebase?\n", settings=FOOTER)
        assert out == f"Squash or rebase?\n\n{pv.AI_MARKER}\n{pv.DEFAULT_FOOTER}"

    def test_token_mode_adds_only_the_invisible_marker(self):
        assert pv.sign("b", settings=TOKEN) == f"b\n\n{pv.AI_MARKER}"

    def test_relayed_posts_are_never_signed(self):
        assert pv.sign("b", post_class="relayed", settings=FOOTER) == "b"
        assert pv.gh_env(post_class="relayed", settings=TOKEN) is None

    def test_signing_twice_signs_once(self):
        once = pv.sign("b", settings=FOOTER)
        assert pv.sign(once, settings=FOOTER) == once

    def test_a_body_quoting_a_signed_post_is_still_signed(self):
        quoted = f"> earlier\n> {pv.AI_MARKER}\n\nMy own words.\nMore."
        assert not pv.is_ai_post(quoted)
        assert pv.is_ai_post(pv.sign(quoted, settings=FOOTER))

    def test_unsign_round_trips(self):
        for s in (FOOTER, TOKEN):
            assert pv.unsign(pv.sign("a\n\nb", settings=s)) == "a\n\nb"
        assert pv.unsign("plain") == "plain"

    def test_unsign_survives_a_changed_footer(self):
        old = pv.sign("b", settings=ProvenanceSettings(mode="footer", footer="-- v1"))
        assert pv.unsign(old) == "b"


class TestGhEnv:
    def test_token_mode_sets_both_gh_token_variables(self):
        env = pv.gh_env(settings=TOKEN, environ={"PATH": "/bin", pv.TOKEN_ENV: " t0k "})
        assert env["GH_TOKEN"] == env["GH_ENTERPRISE_TOKEN"] == "t0k"
        assert env["PATH"] == "/bin"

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

    def test_process_env_reaches_gh(self, monkeypatch):
        seen = self._capture(monkeypatch, '{"data": {}}')
        util.gh_graphql("q", process_env={"GH_TOKEN": "t"})
        util.gh_api("x", process_env={"GH_TOKEN": "t"})
        assert [kw["env"] for kw in seen] == [{"GH_TOKEN": "t"}] * 2


class _FakeGh:
    def __init__(self):
        self.calls = []

    def __call__(self, query, *, process_env=None, **variables):
        self.calls.append((query, variables, process_env))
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

    def posted(self):
        return [c for c in self.calls if "createDiscussion" in c[0]][0]


class TestQaPosting:
    def test_ask_signs_the_question_in_footer_mode(self, mode, monkeypatch):
        mode("footer")
        fake = _FakeGh()
        monkeypatch.setattr(qa, "gh_graphql", fake)
        qa.ask("o/r", "t", "Which?", reuse=False)
        (_, variables, env) = fake.posted()
        assert pv.is_ai_post(variables["body"])
        assert env is None

    def test_ask_posts_with_the_ai_token_in_token_mode(self, mode, monkeypatch):
        mode("token", token="t0k")
        fake = _FakeGh()
        monkeypatch.setattr(qa, "gh_graphql", fake)
        qa.ask("o/r", "t", "Which?", reuse=False)
        assert fake.posted()[2]["GH_TOKEN"] == "t0k"

    def test_reads_before_posting_use_the_operator_login(self, mode, monkeypatch):
        mode("token", token="t0k")
        fake = _FakeGh()
        monkeypatch.setattr(qa, "gh_graphql", fake)
        qa.ask("o/r", "t", "Which?", reuse=False)
        reads = [c for c in fake.calls if "createDiscussion" not in c[0]]
        assert reads and all(env is None for _, _, env in reads)

    def test_injected_settings_win_over_the_environment(self, mode, monkeypatch):
        mode("token")  # no token: resolving the environment would fail
        fake = _FakeGh()
        monkeypatch.setattr(qa, "gh_graphql", fake)
        qa.ask("o/r", "t", "Which?", reuse=False, provenance=FOOTER)
        assert pv.is_ai_post(fake.posted()[1]["body"])

    def test_token_mode_without_a_token_fails_before_any_call(self, mode, monkeypatch):
        mode("token")
        fake = _FakeGh()
        monkeypatch.setattr(qa, "gh_graphql", fake)
        with pytest.raises(EnvironmentError):
            qa.ask("o/r", "t", "Which?")
        assert fake.calls == []

    def test_default_mode_posts_exactly_as_before(self, mode, monkeypatch):
        fake = _FakeGh()
        monkeypatch.setattr(qa, "gh_graphql", fake)
        qa.ask("o/r", "t", "Which?", mention=["ana"], reuse=False)
        (_, variables, env) = fake.posted()
        assert (variables["body"], env) == ("For @ana:\n\nWhich?", None)


def _c(login, body, when, assoc="OWNER"):
    return {
        "author": {"login": login},
        "authorAssociation": assoc,
        "createdAt": when,
        "body": body,
    }


class TestQaAnswers:
    def test_one_account_footer_mode_the_operators_plain_reply_is_the_answer(self):
        """Agent and operator post as `me`: the signature tells them apart."""
        question = {
            "author": {"login": "me"},
            "body": pv.sign("Squash or rebase?", settings=FOOTER),
            "comments": {
                "nodes": [
                    _c("me", pv.sign("Adding context.", settings=FOOTER), "1"),
                    _c("me", "Rebase.", "2"),
                ]
            },
        }
        answer = qa.find_answer(question)
        assert (answer["author"], answer["body"]) == ("me", "Rebase.")

    def test_one_account_the_agents_follow_up_hands_the_ball_back(self):
        question = {
            "author": {"login": "me"},
            "body": pv.sign("Squash or rebase?", settings=FOOTER),
            "comments": {
                "nodes": [
                    _c("me", "Which version?", "1"),
                    _c("me", pv.sign("The 2.x line.", settings=FOOTER), "2"),
                ]
            },
        }
        assert qa.question_status(question) == "unanswered"

    def test_an_unsigned_question_keeps_the_login_rule(self):
        """Default mode: a marker typed into a reply changes nothing."""
        question = {"author": {"login": "bot"}, "body": "Squash or rebase?"}
        spoof = _c("ana", f"Rebase.\n\n{pv.AI_MARKER}", "1", assoc="MEMBER")
        assert qa.collaborator_reply(spoof, question)
        assert not qa.collaborator_reply(_c("bot", "x", "1"), question)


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

    def test_token_mode_posts_with_the_ai_token(self, mode, monkeypatch, tmp_path):
        from ge import memory

        mode("token", token="t0k")
        seen = {}

        def fake_run(cmd, **kwargs):
            seen.update(kwargs)
            return subprocess.CompletedProcess(cmd, 0, "{}", "")

        monkeypatch.setattr(memory, "_check_gh", lambda: None)
        monkeypatch.setattr(memory.subprocess, "run", fake_run)
        memory.DecisionLog("o/r", 1, cache_dir=tmp_path).append("Try X")
        assert seen["env"]["GH_TOKEN"] == "t0k"

    def test_a_bad_setting_fails_when_the_log_is_made(self, mode, tmp_path):
        """run.py swallows errors from append; the log's constructor is not inside that."""
        from ge import memory

        mode("token")
        with pytest.raises(EnvironmentError):
            memory.DecisionLog("o/r", 1, cache_dir=tmp_path)
        mode("bot")
        with pytest.raises(ValueError):
            memory.DecisionLog("o/r", 1, cache_dir=tmp_path)

    def test_the_generic_comment_helper_posts_as_the_operator_by_default(
        self, monkeypatch
    ):
        from ge import memory

        seen = {}

        def fake_run(cmd, **kwargs):
            seen.update(kwargs)
            return subprocess.CompletedProcess(cmd, 0, "{}", "")

        monkeypatch.setattr(memory, "_check_gh", lambda: None)
        monkeypatch.setattr(memory.subprocess, "run", fake_run)
        memory._post_issue_comment("o/r", 1, "b")
        assert "env" not in seen


class TestTokenProvider:
    """A token that expires is renewed between posts (ge#28)."""

    def test_provider_is_asked_for_each_post(self):
        tokens = iter(["t1", "t2"])
        s = ProvenanceSettings(mode="token", token_provider=lambda: next(tokens))
        assert pv.gh_env(settings=s, environ={})["GH_TOKEN"] == "t1"
        assert pv.gh_env(settings=s, environ={})["GH_TOKEN"] == "t2"

    def test_provider_wins_over_the_fixed_variable(self):
        s = ProvenanceSettings(mode="token", token_provider=lambda: "fresh")
        env = pv.gh_env(settings=s, environ={pv.TOKEN_ENV: "old"})
        assert env["GH_TOKEN"] == env["GH_ENTERPRISE_TOKEN"] == "fresh"

    def test_fixed_variable_is_still_the_default_provider(self):
        assert pv.gh_env(settings=TOKEN, environ={pv.TOKEN_ENV: "x"})["GH_TOKEN"] == "x"

    def test_empty_token_from_a_provider_is_an_error_that_leaks_nothing(self):
        s = ProvenanceSettings(mode="token", token_provider=lambda: "  ")
        with pytest.raises(EnvironmentError, match="returned no token"):
            pv.gh_env(settings=s, environ={})

    def test_resolve_settings_fails_at_start_when_the_provider_fails(self):
        def boom():
            raise EnvironmentError("mint failed")

        with pytest.raises(EnvironmentError, match="mint failed"):
            pv.resolve_settings(ProvenanceSettings(mode="token", token_provider=boom))

    def test_provider_never_shows_in_repr(self):
        assert "token_provider" not in repr(
            ProvenanceSettings(mode="token", token_provider=lambda: "s3cret")
        )

    def test_cached_token_mints_again_only_after_the_ttl(self):
        now, minted = [0.0], []

        def mint():
            minted.append(1)
            return f"t{len(minted)}"

        c = pv.CachedToken(mint, ttl=3000, clock=lambda: now[0])
        assert [c(), c()] == ["t1", "t1"]
        now[0] = 2999
        assert c() == "t1"
        now[0] = 3000
        assert c() == "t2" and len(minted) == 2

    def test_a_run_longer_than_an_hour_keeps_posting_with_a_live_token(self):
        """The issue's acceptance: an App token expires at 3600 s; the posts after that
        still carry a token minted within the hour."""
        now, born = [0.0], {}

        def mint():
            tok = f"app-{int(now[0])}"
            born[tok] = now[0]
            return tok

        s = ProvenanceSettings(
            mode="token", token_provider=pv.CachedToken(mint, clock=lambda: now[0])
        )
        for t in range(0, 3 * 3600, 600):  # a post every 10 minutes for three hours
            now[0] = t
            used = pv.gh_env(settings=s, environ={})["GH_TOKEN"]
            assert t - born[used] < 3600

    def test_settings_from_env_wires_a_shared_cached_command_provider(self):
        env = {pv.MODE_ENV: "token", pv.TOKEN_CMD_ENV: "echo cmd-token"}
        s1, s2 = pv.settings_from_env(env), pv.settings_from_env(env)
        assert isinstance(s1.token_provider, pv.CachedToken)
        assert s1.token_provider is s2.token_provider  # separate calls share the cache
        assert pv.gh_env(settings=s1, environ={})["GH_TOKEN"] == "cmd-token"

    def test_command_is_not_parsed_outside_token_mode(self):
        env = {pv.TOKEN_CMD_ENV: "echo 'unbalanced"}
        assert pv.settings_from_env(env).token_provider is None
        with pytest.raises(EnvironmentError, match="unbalanced quotes"):
            pv.settings_from_env({**env, pv.MODE_ENV: "token"})

    def test_command_must_print_the_token_alone(self):
        with pytest.raises(EnvironmentError, match="token alone") as e:
            pv.command_token(["echo", '{"token": "ghs_x"}'])
        assert "ghs_x" not in str(e.value)

    def test_timeout_leaves_no_context_that_could_hold_output(self):
        def run(*a, **k):
            raise subprocess.TimeoutExpired("c", 60, output=b"PARTIALSECRET")

        with pytest.raises(EnvironmentError, match="TimeoutExpired") as e:
            pv.command_token(["c"], run=run)
        assert e.value.__context__ is None and "PARTIALSECRET" not in str(e.value)

    def test_default_clock_is_wall_time(self):
        import inspect

        assert inspect.signature(pv.CachedToken).parameters["clock"].default is __import__("time").time

    def test_command_failure_names_the_command_not_its_output(self):
        with pytest.raises(EnvironmentError, match=r"'sh' exited with status 3") as e:
            pv.command_token(["sh", "-c", "echo SECRETOUT; exit 3"])
        assert "SECRETOUT" not in str(e.value)

    def test_missing_command_is_a_clear_error(self):
        with pytest.raises(EnvironmentError, match="could not run"):
            pv.command_token(["no-such-command-xyz"])

    def test_missing_token_message_mentions_the_command_option(self):
        with pytest.raises(EnvironmentError, match=pv.TOKEN_CMD_ENV):
            pv.gh_env(settings=TOKEN, environ={})
