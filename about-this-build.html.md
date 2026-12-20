# About this build

This documentation was built on **2026-12-20 11:42 UTC** from commit 5fda766 on branch main, for **ge 0.1.34** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 5fda766da810e78990e40f5908bccdc2cfa8b684 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/ge             |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/ge                                                                     |
| Run          | 50620397897                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 5fda766da810e78990e40f5908bccdc2cfa8b684 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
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

Latest release: 0.1.34, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/addaix/ge && cd ge
git checkout 5fda766da810e78990e40f5908bccdc2cfa8b684
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
