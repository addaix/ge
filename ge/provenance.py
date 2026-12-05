"""Post provenance: which identity an AI-authored GitHub post is signed as.

Every post ge makes is one of two classes:

- ``relayed``: the operator directed it and it is their work. It always goes out as
  the operator: the ``gh`` account, as written. Issues filed from the operator's
  records (:mod:`ge.batch`), status changes (:mod:`ge.status`) and the shared
  roadmap and triage bodies (:mod:`ge.memory`) are relayed.
- ``ai``: the agent's own words: a question it asks or closes in :mod:`ge.qa`, a
  decision it logs in :class:`ge.memory.DecisionLog`. How it is signed is the one
  setting, ``GE_POST_PROVENANCE``:

==============  ==============================================================
Mode            An ``ai`` post is
==============  ==============================================================
``operator``    posted by the ``gh`` account, as written. **The default**: ge's
                behaviour before this setting existed.
``footer``      posted by the ``gh`` account, signed with a footer, so a reader
                (and :mod:`ge.qa`) can tell the agent's posts from the
                operator's on a single account.
``token``       posted with the token in ``GE_AI_GH_TOKEN``: a second account's
                token, or a GitHub App installation token (the app is then the
                author). Such a token expires after an hour: for a longer run
                give a *token provider* instead (below).
==============  ==============================================================

**Tokens that expire.** In ``token`` mode the token comes from a provider, a callable
returning a fresh token, which :func:`gh_env` calls for each post. Set
``GE_AI_GH_TOKEN_CMD`` to a command that prints one (it is split like a shell line, run
without a shell, and it must print a newly minted token alone; the token is cached for :data:`TOKEN_TTL_SEC`, safely under an App
token's hour, so a run mints a few tokens, not one per post), or pass
``ProvenanceSettings(token_provider=...)``. The fixed ``GE_AI_GH_TOKEN`` stays the
default provider. :class:`CachedToken` is the cache, with an injectable clock.

In ``footer`` and ``token`` modes an ``ai`` post ends with a signature: an invisible
marker (:data:`AI_MARKER`), then the footer in ``footer`` mode. :func:`is_ai_post`
recognises it whatever the account.

Callers resolve the settings once (:func:`resolve_settings`, which also checks that
``token`` mode has its token) and pass them to :func:`sign` and :func:`gh_env`.

>>> s = ProvenanceSettings(mode="footer")
>>> signed = sign("Squash or rebase?", settings=s)
>>> is_ai_post(signed), unsign(signed)
(True, 'Squash or rebase?')
>>> sign("Squash or rebase?", settings=ProvenanceSettings())
'Squash or rebase?'
>>> sign("Filed for you.", post_class="relayed", settings=s)
'Filed for you.'
"""

import functools
import os
import shlex
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Mapping, Optional

MODE_ENV = "GE_POST_PROVENANCE"
"""The setting: ``operator`` (default), ``footer`` or ``token``."""

TOKEN_ENV = "GE_AI_GH_TOKEN"
"""Where ``token`` mode reads the AI identity's token from."""

TOKEN_CMD_ENV = "GE_AI_GH_TOKEN_CMD"
"""A command that prints a fresh token (a provider for tokens that expire)."""

TOKEN_TTL_SEC = 45 * 60
"""How long a minted token is reused: an App installation token lives 60 minutes."""

MODES = ("operator", "footer", "token")
DEFAULT_MODE = "operator"
POST_CLASSES = ("relayed", "ai")

AI_MARKER = "<!-- ge:ai-post -->"
"""Invisible on GitHub; starts the signature of an AI-originated post."""

DEFAULT_FOOTER = "<sub>Posted by an AI agent on the operator's behalf.</sub>"

_GH_TOKEN_VARS = ("GH_TOKEN", "GH_ENTERPRISE_TOKEN")
"""``gh`` reads GH_TOKEN for github.com and GH_ENTERPRISE_TOKEN for a GitHub
Enterprise Server host; both are set, so the AI identity is used on either."""


class CachedToken:
    """A token provider that mints through ``mint`` and reuses the result for ``ttl`` seconds.

    ``clock`` is injectable so expiry is testable. The default is wall-clock time:
    a monotonic clock stops while the machine sleeps, but a token's hour does not.

    >>> now = [0.0]; n = iter('abc')
    >>> t = CachedToken(lambda: next(n), ttl=10, clock=lambda: now[0])
    >>> t(), t()
    ('a', 'a')
    >>> now[0] = 11; t()
    'b'
    """

    def __init__(
        self,
        mint: Callable[[], str],
        *,
        ttl: float = TOKEN_TTL_SEC,
        clock: Callable[[], float] = time.time,
    ):
        self._mint, self._ttl, self._clock = mint, ttl, clock
        self._token: Optional[str] = None
        self._expires = 0.0
        self._lock = threading.Lock()

    def __call__(self) -> str:
        with self._lock:
            now = self._clock()
            if self._token is None or now >= self._expires:
                self._token, self._expires = self._mint(), now + self._ttl
            return self._token


def command_token(argv: "list[str]", *, run=subprocess.run) -> str:
    """The token a command prints, alone. Errors name the command, never its output.

    >>> command_token(['echo', ' t0k '])
    't0k'
    """
    failure = None
    try:
        out = run(argv, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        failure = f"could not run {argv[0]!r}: {type(e).__name__}"
    # raised outside the except block: no __context__ (a timeout holds partial output)
    if failure:
        raise EnvironmentError(f"{TOKEN_CMD_ENV}: {failure}")
    if out.returncode != 0:
        raise EnvironmentError(
            f"{TOKEN_CMD_ENV}: {argv[0]!r} exited with status {out.returncode}"
        )
    token = out.stdout.strip()
    if len(token.split()) > 1:
        raise EnvironmentError(
            f"{TOKEN_CMD_ENV}: {argv[0]!r} must print the token alone, "
            "not several words or JSON (e.g. use --jq .token)"
        )
    return token


@functools.lru_cache(maxsize=None)
def _command_provider(command: str) -> "CachedToken":
    """One cached provider per command line, so separate calls share a token."""
    try:
        argv = shlex.split(command)
    except ValueError:
        raise EnvironmentError(f"{TOKEN_CMD_ENV}: unbalanced quotes") from None
    return CachedToken(functools.partial(command_token, argv))


@dataclass(frozen=True)
class ProvenanceSettings:
    """How ``ai`` posts are signed. :func:`settings_from_env` reads the setting;
    ``footer``, ``token_env`` and ``token_provider`` are for callers that construct
    settings themselves. ``token_provider`` (``token`` mode; default ``None``: read
    ``token_env``) is called for each post and returns the token to post with."""

    mode: str = DEFAULT_MODE
    footer: str = DEFAULT_FOOTER
    token_env: str = TOKEN_ENV
    token_provider: Optional[Callable[[], str]] = field(
        default=None, repr=False, compare=False
    )

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(
                f"{MODE_ENV} must be one of {', '.join(MODES)}, not {self.mode!r}"
            )


def settings_from_env(
    environ: Optional[Mapping[str, str]] = None,
) -> ProvenanceSettings:
    """The settings from ``GE_POST_PROVENANCE`` (unset or empty: ``operator``).

    >>> settings_from_env({}).mode
    'operator'
    >>> settings_from_env({'GE_POST_PROVENANCE': ' Footer '}).mode
    'footer'
    >>> settings_from_env({'GE_POST_PROVENANCE': 'token', 'GE_AI_GH_TOKEN_CMD': 'echo t0k'}).token_provider()
    't0k'
    """
    environ = os.environ if environ is None else environ
    mode = (environ.get(MODE_ENV) or DEFAULT_MODE).strip().lower()
    cmd = (environ.get(TOKEN_CMD_ENV) or "").strip()
    provider = _command_provider(cmd) if cmd and mode == "token" else None
    return ProvenanceSettings(mode=mode, token_provider=provider)


def resolve_settings(
    settings: Optional[ProvenanceSettings] = None,
    *,
    environ: Optional[Mapping[str, str]] = None,
) -> ProvenanceSettings:
    """``settings``, or the environment's; raises at once when ``token`` mode has
    no token, so a run fails when it starts rather than at its first post."""
    s = settings if settings is not None else settings_from_env(environ)
    if s.mode == "token":
        _token(s, environ)
    return s


def _token(s: ProvenanceSettings, environ: Optional[Mapping[str, str]]) -> str:
    if s.token_provider is not None:
        token = (s.token_provider() or "").strip()
        if not token:
            raise EnvironmentError(
                f"{MODE_ENV}=token: the token provider returned no token"
            )
        return token
    environ = os.environ if environ is None else environ
    token = (environ.get(s.token_env) or "").strip()
    if not token:
        raise EnvironmentError(
            f"{MODE_ENV}=token needs the AI identity's token in {s.token_env} "
            f"(a second account's token, or a GitHub App installation token), "
            f"or a command that prints one in {TOKEN_CMD_ENV}."
        )
    return token


def _check_class(post_class: str) -> None:
    if post_class not in POST_CLASSES:
        raise ValueError(f"post_class must be one of {', '.join(POST_CLASSES)}")


def _signature(s: ProvenanceSettings) -> str:
    return f"{AI_MARKER}\n{s.footer}" if s.mode == "footer" else AI_MARKER


def sign(
    body: str,
    *,
    post_class: str = "ai",
    settings: Optional[ProvenanceSettings] = None,
) -> str:
    """The body to post: unchanged unless an ``ai`` post in a non-default mode."""
    _check_class(post_class)
    s = settings if settings is not None else settings_from_env()
    if post_class == "relayed" or s.mode == "operator" or is_ai_post(body):
        return body
    return f"{body.rstrip()}\n\n{_signature(s)}"


def is_ai_post(body: Optional[str]) -> bool:
    """Does this post end with the signature :func:`sign` adds?

    Only a marker in the signature position counts (at most one line after it), so
    a reply that quotes an AI post and goes on is still the person's own.

    >>> is_ai_post('b\\n\\n<!-- ge:ai-post -->\\n<sub>by a bot</sub>')
    True
    >>> is_ai_post('> b\\n> <!-- ge:ai-post -->\\n\\nUse B.\\nThanks.')
    False
    """
    body = (body or "").rstrip()
    at = body.rfind(AI_MARKER)
    if at < 0:
        return False
    return "\n" not in body[at + len(AI_MARKER) :].strip()


def unsign(body: str) -> str:
    """The body as written: everything from the signature on removed.

    >>> unsign(sign('a', settings=ProvenanceSettings(mode='footer', footer='old')))
    'a'
    """
    if not is_ai_post(body):
        return body
    return body.rstrip()[: body.rstrip().rfind(AI_MARKER)].rstrip()


def gh_env(
    *,
    post_class: str = "ai",
    settings: Optional[ProvenanceSettings] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> Optional[dict]:
    """The environment ``gh`` runs with for this post, or ``None`` for the default.

    ``token`` mode puts the AI identity's token in ``GH_TOKEN`` and
    ``GH_ENTERPRISE_TOKEN`` (which ``gh`` prefers over its stored login) for
    ``ai`` posts. The token is asked of the settings' provider at each call, so a token
    that expires is renewed between posts.

    >>> gh_env(settings=ProvenanceSettings()) is None
    True
    >>> env = gh_env(settings=ProvenanceSettings(mode='token'), environ={'GE_AI_GH_TOKEN': 't0k'})
    >>> env['GH_TOKEN'], env['GH_ENTERPRISE_TOKEN']
    ('t0k', 't0k')
    """
    _check_class(post_class)
    s = settings if settings is not None else settings_from_env(environ)
    if post_class == "relayed" or s.mode != "token":
        return None
    token = _token(s, environ)
    environ = os.environ if environ is None else environ
    return {**environ, **{var: token for var in _GH_TOKEN_VARS}}
