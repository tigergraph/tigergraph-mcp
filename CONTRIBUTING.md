# Contributing to tigergraph-mcp

Thanks for helping build the TigerGraph MCP server. This guide covers how to set up, pick an issue, and get a pull request merged. Everyone who takes part follows our [Code of Conduct](CODE_OF_CONDUCT.md).

## Quick start

You need Python 3.10 to 3.14 and git. Check with `python3 --version`: the `python3` built into macOS is often 3.9, which is too old. The unit tests mock TigerGraph, so you do not need a database to start.

```bash
# 1. Fork the repo on GitHub, then clone your fork
git clone https://github.com/<your-username>/tigergraph-mcp.git
cd tigergraph-mcp

# 2. Create a virtual environment and install with dev extras
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[llm,dev]"

# 3. Run the tests
python -m pytest tests/ -q
```

Run the tests once before you change anything. They take a few seconds and need no database. A clean pass tells you your setup works. It also gives you a baseline: if a test fails after your change, you know your change caused it. If tests fail on a fresh clone, open an issue.

### Trying your change against a real TigerGraph

To check a change end to end, you need TigerGraph 4.1 or later (4.2 or later for vector features). Use a local install from the [Downloads page](https://dl.tigergraph.com/) or a [TigerGraph Savanna](https://savanna.tgcloud.io/) workspace. Put your connection details in a `.env` file at the repo root (it is git-ignored). Use one of these:

```bash
# Option A: TigerGraph Savanna, with a database secret
# (create the secret in your Savanna workspace; no username or password needed)
TG_HOST=https://<your-workspace>.i.tgcloud.io
TG_SECRET=<your-database-secret>
TG_TGCLOUD=true
TG_GRAPHNAME=MyGraph
```

```bash
# Option B: local TigerGraph, with a database username and password
TG_HOST=http://localhost
TG_USERNAME=tigergraph
TG_PASSWORD=tigergraph
TG_GRAPHNAME=MyGraph
```

Then start the server with `tigergraph-mcp`. The [README](README.md#configuration) lists every setting. Never commit a `.env` file or paste real credentials in an issue or pull request.

## Finding something to work on

1. **Pick an issue that's already written.** You don't need to find bugs yourself: the [open issues](https://github.com/tigergraph/tigergraph-mcp/issues) already describe the problem, where it is in the code, and what "done" looks like. New here? Start with one labeled [`good first issue`](https://github.com/tigergraph/tigergraph-mcp/labels/good%20first%20issue). Want something bigger? Look for [`help wanted`](https://github.com/tigergraph/tigergraph-mcp/labels/help%20wanted). Any open issue that isn't assigned to someone yet is yours to claim, unless it touches a [maintainer-only area](#ground-rules).
2. **Claim it before you code.** Comment on the issue, for example "I'd like to work on this", and wait for a maintainer to assign it to you. The first person to ask gets it.
3. Work on **one issue at a time**. Once your pull request is merged, claim the next one.
4. A claim lapses after **7 days** with no pull request, and the issue goes back to the pool. If you need more time, say so on the issue.

**Your own idea?** Open a feature request first and wait for a maintainer to approve it before you write code. Pull requests for unapproved ideas may be closed.

## Making a change

- Branch from `main` in your fork: `git checkout -b fix-add-edges-zero-id`.
- Keep a pull request to one issue. Small, focused pull requests get reviewed faster.
- Match the style of the code around you. New Python files start with the same Apache-2.0 header as the existing ones.
- Add or update tests for every behavior change. Tests live in `tests/` and use `MCPToolTestBase` from `tests/mcp.py`, which mocks the TigerGraph connection.
- For a change users will notice, add a line under `## [Unreleased]` in [CHANGELOG.md](CHANGELOG.md), in the same style as the entries already there.
- Update the README when you add a tool, a setting or a command-line flag.

### Adding a new MCP tool

A tool is wired in at several places. The tests catch most missed steps, but not all of them:

1. **Implement it** in `tigergraph_mcp/tools/<area>_tools.py`: a pydantic input model, the async function, and a `<name>_tool = Tool(...)` definition whose description follows the existing **Use When / Quick Start / Tips / Related Tools** layout.
2. **Name it** in `tigergraph_mcp/tool_names.py` (`tigergraph__<name>`).
3. **Export it** from `tigergraph_mcp/tools/__init__.py`: the function, the `_tool`, and both entries in `__all__`.
4. **Register it** in `tigergraph_mcp/tools/tool_registry.py`.
5. **Dispatch it** with a `case` arm in `tigergraph_mcp/server.py`.
6. **Describe it** with a `ToolMetadata` entry in `tigergraph_mcp/tool_metadata.py`: category, related tools and keywords.
7. **Classify it** in `tigergraph_mcp/tool_annotations.py`: add it to `READ_ONLY`, `DESTRUCTIVE`, `IDEMPOTENT` and `OPEN_WORLD` as they apply. This decides whether a client runs it without asking, so get it right.
8. **Test it** in `tests/test_<area>_tools.py`, covering success and error cases.
9. **Document it** in the README's *Available Tools* list and in the CHANGELOG.

## Opening a pull request

- Open the pull request against `main` and fill in the template that appears in the description box. Link the issue with `Closes #123`.
- Give it a short title that says what changes, such as `Fix add_edges dropping vertex ID 0`.
- CI runs the tests on Python 3.10 to 3.14 and checks the plugin manifests. For a first-time contributor, a maintainer may need to approve the CI run first.
- Opening it as a draft is fine if you want early feedback.

### Review

1. A maintainer aims to give a first review within **2 business days**.
2. A TigerGraph engineer does the final review and merges. We squash-merge, so your commits don't need to be tidy.
3. Please reply to review comments or push fixes within 7 days, or the pull request may be closed. You can reopen it later.

Maintainers may close pull requests that are untested, low effort, not linked to an assigned issue, or that the author cannot explain.

## Ground rules

- **No new dependencies** unless a TigerGraph engineer approves them on the issue *before* you open the pull request.
- **Maintainer-only areas.** We don't accept outside pull requests that change these:
  - authentication and credential handling (`connection_manager.py`, `http_middleware.py`, token and password logic)
  - the behavior of tools that delete data (the `DESTRUCTIVE` set in `tool_annotations.py`)
  - CI, release and packaging files (`.github/`, `build.sh`, `tigergraph-mcp-recipe/`, `server.json`, `plugins/`, `.claude-plugin/`, the version in `pyproject.toml`)
- **AI-assisted code is welcome**, but you must have run and tested it, and be able to explain every line in review.
- **Security problems** are never reported in public issues. See [SECURITY.md](SECURITY.md).

## Best Contributor of the Month

Each month, the maintainers pick the best contribution merged that month. Its author receives **US $100** and a shout-out from TigerGraph. There is nothing to sign up for: every merged pull request counts.

**What counts**
- A pull request counts toward the month it is **merged** in (UTC), not the month it was opened.
- Code, tests and documentation all count. Security reports are handled privately and are not part of the award.

**How the winner is chosen.** The maintainers judge each merged pull request on:

| Criterion | What we look for |
| --- | --- |
| Impact | How useful the change is to people who use tigergraph-mcp |
| Quality | Working code, good tests, clear docs, fits the codebase |
| Difficulty | How hard the problem was |
| Collaboration | How the contributor handled review feedback and helped others |

More pull requests do not mean a better chance: one strong fix beats many tiny ones, and splitting work into small pull requests does not help. The maintainers' decision is final. If no contribution in a month meets the bar, there may be no award that month.

**Announcement and payment.** The winner is announced in the first week of the following month, and contacted through GitHub to arrange payment. The award lapses if they don't reply within 30 days. The winner is responsible for any taxes in their country.

**Eligibility.** TigerGraph employees, interns and contractors can't win. TigerGraph can only pay where the law allows it. Contributions must be your own work: plagiarism, gaming the rules or a Code of Conduct breach disqualifies you. TigerGraph may change or end the award at any time, but changes never affect a month that has already started.

## Licensing of contributions

This project is licensed under [Apache-2.0](LICENSE). Under section 5 of that license, anything you submit in a pull request is contributed under the same license.

## Getting help

- Questions about an issue: comment on the issue.
- Setup or usage questions: open a [Question](https://github.com/tigergraph/tigergraph-mcp/issues/new/choose) issue.
- Chat with other contributors and the TigerGraph team: [TigerGraph Discord](https://discord.gg/dQqApnwy9v).
- TigerGraph and GSQL reference: [TigerGraph documentation](https://www.tigergraph.com/docs/home/).

Decisions about what gets built or merged are made on GitHub, not in chat.
