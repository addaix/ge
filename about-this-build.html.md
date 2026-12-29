# About this build

This documentation was built on **2026-12-29 00:23 UTC** from commit 9d2735c on branch main, for **ge 0.1.37** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.37) is behind the latest release on PyPI (0.1.38): `pip install ge` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 9d2735c4f271e9aabd19d8fda37554bebbcd3c6b |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/ge             |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/ge                                                                     |
| Run          | 52416181882                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 9d2735c4f271e9aabd19d8fda37554bebbcd3c6b (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.36  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme sphinxawesome_theme) |
| accent        | #356708                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

Latest release: 0.1.38, newer than the documented version (0.1.37).

## Reproduce

```bash
git clone https://github.com/addaix/ge && cd ge
git checkout 9d2735c4f271e9aabd19d8fda37554bebbcd3c6b
pip install "epythet==0.2.36"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
