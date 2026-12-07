# Security Policy

## Reporting a vulnerability

**Please do not report security problems in public issues, pull requests or chat.**

Report them privately on GitHub: go to the [Security tab](https://github.com/tigergraph/tigergraph-mcp/security) and choose **Report a vulnerability**. Only the maintainers can see your report.

Please include:

- the tigergraph-mcp version, plus the Python, MCP SDK and TigerGraph versions
- what an attacker could do, and the steps to reproduce it
- any proof-of-concept code, with real credentials removed

Reports found or written with AI tools are welcome, but by sending one you confirm that you have checked it yourself and reproduced the problem.

We aim to acknowledge your report within **3 business days** and to keep you updated until it is fixed. Please give us a reasonable time to release a fix before you disclose the problem publicly. We credit reporters in the release notes unless you would rather stay anonymous.

## Supported versions

Security fixes go into the latest release on PyPI and conda. Please upgrade to the latest version before you report a problem.

## Scope

In scope: the code in this repository, which covers the MCP server, its tools, the connection and authentication handling, and the plugin manifests.

Out of scope: vulnerabilities in TigerGraph itself or in `pyTigerGraph`. Report those to [TigerGraph support](https://www.tigergraph.com/support/).
