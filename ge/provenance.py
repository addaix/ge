"""Post provenance: which identity an AI-authored GitHub post is signed as.

Every post ge makes is one of two classes:

- ``relayed``: the operator directed it and it is their work (an issue filed from
  their records). It always goes out as the operator: the ``gh`` account, as written.
- ``ai``: the agent's own words (a question it asks in :mod:`ge.qa`, a decision it
  logs in :class:`ge.memory.DecisionLog`). How it is signed is the one setting,
  ``GE_POST_PROVENANCE``:

==============  ==============================================================
Mode            An ``ai`` post is
==============  ==============================================================
``operator``    posted by the ``gh`` account, as written. **The default**: ge's
                behaviour before this setting existed.
``footer``      posted by the ``gh`` account, with an attribution footer, so a
                reader (and :mod:`ge.qa`) can tell the agent's posts from the
                operator's on a single account.
``token``       posted with the token in ``GE_AI_GH_TOKEN``: a second account's
                token, or a GitHub App installation token (posts then show the
                app as author).
==============  ==============================================================

In ``footer`` and ``token`` modes an ``ai`` post also carries an invisible marker
(:data:`AI_MARKER`), so :func:`is_ai_post` recognises it whatever the account.

>>> s = ProvenanceSettings(mode="footer")
>>> signed = sign("Squash or rebase?", settings=s)
>>> is_ai_post(signed), unsign(signed)
(True, 'Squash or rebase?')
>>> sign("Squash or rebase?", settings=ProvenanceSettings())
'Squash or rebase?'
>>> sign("Filed for you.", post_class="relayed", settings=s)
'Filed for you.'
"""

import os
from dataclasses import dataclass
from typing import Mapping, Optional

MODE_ENV = "GE_POST_PROVENANCE"
"""The setting: ``operator`` (default), ``footer`` or ``token``."""

TOKEN_ENV = "GE_AI_GH_TOKEN"
"""Where ``token`` mode reads the AI identity's token from."""

MODES = ("operator", "footer", "token")
DEFAULT_MODE = "operator"
POST_CLASSES = ("relayed", "ai")

AI_MARKER = "<!-- ge:ai-post -->"
"""Invisible on GitHub; marks a post as AI-originated in every non-default mode."""

DEFAULT_FOOTER = "<sub>Posted by an AI agent on the operator's behalf.</sub>"


@dataclass(frozen=True)
class ProvenanceSettings:
    """How ``ai`` posts are signed. :func:`settings_from_env` reads the setting."""

    mode: str = DEFAULT_MODE
    footer: str = DEFAULT_FOOTER
    token_env: str = TOKEN_ENV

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
    """
    environ = os.environ if environ is None else environ
    mode = (environ.get(MODE_ENV) or DEFAULT_MODE).strip().lower()
    return ProvenanceSettings(mode=mode)


def _resolve(settings: Optional[ProvenanceSettings], post_class: str):
    if post_class not in POST_CLASSES:
        raise ValueError(f"post_class must be one of {', '.join(POST_CLASSES)}")
    return settings if settings is not None else settings_from_env()


def sign(
    body: str,
    *,
    post_class: str = "ai",
    settings: Optional[ProvenanceSettings] = None,
) -> str:
    """The body to post: unchanged unless an ``ai`` post in a non-default mode."""
    s = _resolve(settings, post_class)
    if post_class == "relayed" or s.mode == "operator" or AI_MARKER in body:
        return body
    if s.mode == "footer":
        return f"{body.rstrip()}\n\n{s.footer}\n{AI_MARKER}"
    return f"{body.rstrip()}\n\n{AI_MARKER}"


def is_ai_post(body: Optional[str]) -> bool:
    """Was this post signed as AI-originated by :func:`sign`?"""
    return AI_MARKER in (body or "")


def unsign(body: str, *, settings: Optional[ProvenanceSettings] = None) -> str:
    """The body as written, footer and marker removed (for parsing posts back)."""
    if not is_ai_post(body):
        return body
    footer = (settings or ProvenanceSettings()).footer
    text = body.replace(AI_MARKER, "").rstrip()
    if text.endswith(footer):
        text = text[: -len(footer)].rstrip()
    return text


def gh_env(
    *,
    post_class: str = "ai",
    settings: Optional[ProvenanceSettings] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> Optional[dict]:
    """The environment ``gh`` runs with for this post, or ``None`` for the default.

    ``token`` mode puts the AI identity's token in ``GH_TOKEN`` (which ``gh``
    prefers over its stored login) for ``ai`` posts.

    >>> gh_env(settings=ProvenanceSettings()) is None
    True
    >>> env = gh_env(settings=ProvenanceSettings(mode='token'), environ={'GE_AI_GH_TOKEN': 't0k'})
    >>> env['GH_TOKEN']
    't0k'
    """
    s = _resolve(settings, post_class)
    if post_class == "relayed" or s.mode != "token":
        return None
    environ = os.environ if environ is None else environ
    token = (environ.get(s.token_env) or "").strip()
    if not token:
        raise EnvironmentError(
            f"{MODE_ENV}=token needs the AI identity's token in {s.token_env} "
            "(a second account's token, or a GitHub App installation token)."
        )
    return {**environ, "GH_TOKEN": token}
