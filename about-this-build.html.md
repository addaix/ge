# About this build

This documentation was built on **2026-12-23 17:53 UTC** from commit e982e9d on branch main, for **ge 0.1.36** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | e982e9d6572092cead7b1b748fc3ac08e88c5d79 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/ge             |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/ge                                                                     |
| Run          | 51399047576                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | e982e9d6572092cead7b1b748fc3ac08e88c5d79 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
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

Latest release: 0.1.36, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/addaix/ge && cd ge
git checkout e982e9d6572092cead7b1b748fc3ac08e88c5d79
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
