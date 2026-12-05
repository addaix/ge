# ge.provenance

Post provenance: which identity an AI-authored GitHub post is signed as.

Every post ge makes is one of two classes:

- `relayed`: the operator directed it and it is their work. It always goes out as
  the operator: the `gh` account, as written. Issues filed from the operator’s
  records ([`ge.batch`](ge.batch.html.md#module-ge.batch)), status changes ([`ge.status`](ge.status.html.md#module-ge.status)) and the shared
  roadmap and triage bodies ([`ge.memory`](ge.memory.html.md#module-ge.memory)) are relayed.
- `ai`: the agent’s own words: a question it asks or closes in [`ge.qa`](ge.qa.html.md#module-ge.qa), a
  decision it logs in [`ge.memory.DecisionLog`](ge.memory.html.md#ge.memory.DecisionLog). How it is signed is the one
  setting, `GE_POST_PROVENANCE`:

| Mode       | An `ai` post is                                                                                                                                                                                                     |
|------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `operator` | posted by the `gh` account, as written. **The default**: ge’s<br/>behaviour before this setting existed.                                                                                                            |
| `footer`   | posted by the `gh` account, signed with a footer, so a reader<br/>(and [`ge.qa`](ge.qa.html.md#module-ge.qa)) can tell the agent’s posts from the<br/>operator’s on a single account. |
| `token`    | posted with the token in `GE_AI_GH_TOKEN`: a second account’s<br/>token, or a GitHub App installation token (the app is then the<br/>author; such a token expires after an hour, so it suits short<br/>runs only).  |

In `footer` and `token` modes an `ai` post ends with a signature: an invisible
marker ([`AI_MARKER`](#ge.provenance.AI_MARKER)), then the footer in `footer` mode. [`is_ai_post()`](#ge.provenance.is_ai_post)
recognises it whatever the account.

Callers resolve the settings once ([`resolve_settings()`](#ge.provenance.resolve_settings), which also checks that
`token` mode has its token) and pass them to [`sign()`](#ge.provenance.sign) and [`gh_env()`](#ge.provenance.gh_env).

```pycon
>>> s = ProvenanceSettings(mode="footer")
>>> signed = sign("Squash or rebase?", settings=s)
>>> is_ai_post(signed), unsign(signed)
(True, 'Squash or rebase?')
>>> sign("Squash or rebase?", settings=ProvenanceSettings())
'Squash or rebase?'
>>> sign("Filed for you.", post_class="relayed", settings=s)
'Filed for you.'
```

### Module Attributes

| [`MODE_ENV`](#ge.provenance.MODE_ENV)   | `operator` (default), `footer` or `token`.                          |
|-------------------------------------------------------------|---------------------------------------------------------------------|
| [`TOKEN_ENV`](#ge.provenance.TOKEN_ENV)  | Where `token` mode reads the AI identity's token from.              |
| [`AI_MARKER`](#ge.provenance.AI_MARKER)  | Invisible on GitHub; starts the signature of an AI-originated post. |

### Functions

| [`gh_env`](#ge.provenance.gh_env)(\*[, post_class, settings, environ])   | The environment `gh` runs with for this post, or `None` for the default.                                                                      |
|------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------|
| [`is_ai_post`](#ge.provenance.is_ai_post)(body)                              | Does this post end with the signature [`sign()`](#ge.provenance.sign) adds?                                           |
| [`resolve_settings`](#ge.provenance.resolve_settings)([settings, environ])         | `settings`, or the environment's; raises at once when `token` mode has no token, so a run fails when it starts rather than at its first post. |
| [`settings_from_env`](#ge.provenance.settings_from_env)([environ])                  | The settings from `GE_POST_PROVENANCE` (unset or empty: `operator`).                                                                          |
| [`sign`](#ge.provenance.sign)(body, \*[, post_class, settings])        | The body to post: unchanged unless an `ai` post in a non-default mode.                                                                        |
| [`unsign`](#ge.provenance.unsign)(body)                                  | The body as written: everything from the signature on removed.                                                                                |

### Classes

| [`ProvenanceSettings`](#ge.provenance.ProvenanceSettings)([mode, footer, token_env])   | How `ai` posts are signed.   |
|--------------------------------------------------------------------------------------------------|------------------------------|

### ge.provenance.AI_MARKER *= '<!-- ge:ai-post -->'*

Invisible on GitHub; starts the signature of an AI-originated post.

### ge.provenance.MODE_ENV *= 'GE_POST_PROVENANCE'*

`operator` (default), `footer` or `token`.

* **Type:**
  The setting

### *class* ge.provenance.ProvenanceSettings(mode='operator', footer="<sub>Posted by an AI agent on the operator's behalf.</sub>", token_env='GE_AI_GH_TOKEN')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

How `ai` posts are signed. [`settings_from_env()`](#ge.provenance.settings_from_env) reads the setting;
`footer` and `token_env` are for callers that construct settings themselves.

### ge.provenance.TOKEN_ENV *= 'GE_AI_GH_TOKEN'*

Where `token` mode reads the AI identity’s token from.

### ge.provenance.gh_env(, post_class='ai', settings=None, environ=None)

The environment `gh` runs with for this post, or `None` for the default.

`token` mode puts the AI identity’s token in `GH_TOKEN` and
`GH_ENTERPRISE_TOKEN` (which `gh` prefers over its stored login) for
`ai` posts.

```pycon
>>> gh_env(settings=ProvenanceSettings()) is None
True
>>> env = gh_env(settings=ProvenanceSettings(mode='token'), environ={'GE_AI_GH_TOKEN': 't0k'})
>>> env['GH_TOKEN'], env['GH_ENTERPRISE_TOKEN']
('t0k', 't0k')
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### ge.provenance.is_ai_post(body)

Does this post end with the signature [`sign()`](#ge.provenance.sign) adds?

Only a marker in the signature position counts (at most one line after it), so
a reply that quotes an AI post and goes on is still the person’s own.

```pycon
>>> is_ai_post('b\n\n<!-- ge:ai-post -->\n<sub>by a bot</sub>')
True
>>> is_ai_post('> b\n> <!-- ge:ai-post -->\n\nUse B.\nThanks.')
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### ge.provenance.resolve_settings(settings=None, , environ=None)

`settings`, or the environment’s; raises at once when `token` mode has
no token, so a run fails when it starts rather than at its first post.

* **Return type:**
  [`ProvenanceSettings`](#ge.provenance.ProvenanceSettings)

### ge.provenance.settings_from_env(environ=None)

The settings from `GE_POST_PROVENANCE` (unset or empty: `operator`).

```pycon
>>> settings_from_env({}).mode
'operator'
>>> settings_from_env({'GE_POST_PROVENANCE': ' Footer '}).mode
'footer'
```

* **Return type:**
  [`ProvenanceSettings`](#ge.provenance.ProvenanceSettings)

### ge.provenance.sign(body, , post_class='ai', settings=None)

The body to post: unchanged unless an `ai` post in a non-default mode.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### ge.provenance.unsign(body)

The body as written: everything from the signature on removed.

```pycon
>>> unsign(sign('a', settings=ProvenanceSettings(mode='footer', footer='old')))
'a'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)
