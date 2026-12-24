# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- **`has_node` reports a missing vertex as `exists: false`** — TigerGraph answers a lookup of an ID that isn't there with error 601, which the tool passed on as a failure, so an agent couldn't tell "doesn't exist" from "something broke". Other errors are still reported as errors, and `exists` is now always `true` or `false`, including for an integer ID `0`, which pyTigerGraph used to refuse as "no ID given".
- **`get_node_degree` rejects an unknown `direction`** — anything other than `outgoing`, `incoming` or `both` is refused before a query runs. A typo such as `out` used to run the `both` query and return an unrelated GSQL error or wrong counts. Leaving `direction` null still counts both directions, and the total now includes outgoing edges too.
- **`get_node_edges` passes `limit` to TigerGraph** — the limit is applied by the server instead of fetching every edge and slicing the list. It must be a positive integer, or null for no limit. `limit=-1` used to drop the vertex's last edge, and `limit=0` used to return every edge; both are now rejected.

## [1.0.5] - 2026-12-21

### Added

- **List and abort running queries** — `get_running_queries` lists the queries running on a graph with their request IDs, and `abort_query` stops them by request ID. A query that ran too long could previously only be bounded in advance, with `timeout_ms`. `abort_query` needs at least one request ID, or `"all"` to stop every query on the graph, and is marked destructive so clients ask before running it. On TigerGraph 4.1 and 4.2, both tools reach only the queries on the node that receives the request.
- **Run installed queries in the background** — `run_installed_query_async` starts an installed query and returns its request ID at once instead of waiting for the result. It takes the same arguments as `run_installed_query`. `get_query_status` reports whether the query is still running, and `get_query_result` fetches its result. Before, an agent waited on a long query and could not stop or check it.
- **Install queries in the background** — `install_queries` installs queries that already exist on the graph without waiting, and `get_query_install_status` reports progress. Requires TigerGraph 4.1 or later.
- **Path finding** — `find_shortest_path` and `find_all_paths` find how vertices are connected, with optional conditions on the vertices and edges a path may use. Before, this needed a hand-written query.
- **Server version and health** — `get_server_info` reports whether the server is reachable and which version it runs.
- **`delete_edge` can delete by condition** — a new `where` argument deletes only the edges whose attributes match, and with it the target ID may be left out to match edges to any target of that type. A condition is written without spaces, such as `amount>100`. Conditions containing `&`, `#`, `+` or `%` are not supported yet.
- **`get_vertex_count` can count the latest data** — a new `realtime` argument skips the count cached for up to 30 seconds.
- **Install in Codex and GitHub Copilot CLI** — the plugin can now be installed in these agents. They read the connection details from a `.env` file rather than prompting for them.

### Changed

- **Install from `tigergraph/tigergraph`** — the plugin is listed in the [tigergraph/tigergraph](https://github.com/tigergraph/tigergraph) marketplace. The marketplace in this repository keeps working for existing installs. To switch, remove it with `claude plugin marketplace remove tigergraph`, then add the new one; the plugin keeps its name.

### Fixed

- **`install_query` creates the query and reports GSQL errors** — a statement that did not start with `USE GRAPH`, such as the tool's own example, returned "Query installed successfully" while TigerGraph rejected it, and a query with type or syntax errors was also reported as created. A statement written as `create query` in lower case, or as `CREATE OR REPLACE QUERY` or `CREATE DISTRIBUTED QUERY`, returned `list index out of range`. The query is now created in the graph its `FOR GRAPH` clause names, or else in the connection's graph, and GSQL errors are reported as failures. Its description and its success message now say that it creates the query and that `install_queries` installs it.
- **`generate_gsql` works again** — it failed on every call with `Failed to generate GSQL query due to: '@@seeds'`.
- **`discover_tools` recommends the tools that fit the task** — common words such as "a" or "the" matched nearly every tool, and results came back in a fixed order rather than by relevance. A task like "cancel a slow running query" returned schema and node tools. Results now fit the task and come back best match first. Tools the server is configured not to serve are no longer recommended.
- **Failed tool calls are flagged as errors** — a tool that failed returned its error message as an ordinary result, so a client or agent that checks the MCP `isError` flag treated the call as a success. Failures now set the flag, under both the 1.x and 2.x MCP SDKs. The message text is unchanged.

### Security

- **`fetch_vector` escapes vertex IDs** — a vertex ID containing a double quote broke the generated query, and text after the quote was run as GSQL. IDs are now escaped. `fetch_vector` and `search_top_k_similarity` also reject vertex type and attribute names that are not valid identifiers, and `search_top_k_similarity` rejects an `ef` that is not a positive integer, before anything runs.

## [1.0.4] - 2026-09-28

### Added

- **Install as a Claude Code plugin** — the repository is now a plugin marketplace, so `claude plugin marketplace add tigergraph/tigergraph-mcp` followed by `claude plugin install tigergraph@tigergraph` replaces installing the package, writing a `.env`, and hand-writing an MCP client config. Claude Code prompts for the TigerGraph host and credentials, holds the password and API token in secure storage, and launches the server with `uvx`. Connection details can be changed later without reinstalling. Requires `uv` on the PATH; the existing pip and conda installs are unaffected.
- **The server reports its own version** — an MCP client's `serverInfo` now carries the tigergraph-mcp version rather than the SDK's, so it is possible to tell which version a session is connected to. This matters for installs that never named one, such as the plugin or a registry entry.
- **Listed in the official MCP Registry** — a `server.json` describes the published PyPI package, so MCP clients and directories that consume the registry can discover the server.
- **`run_query` accepts parameters** — a new `params` argument supplies values for the parameters an interpreted query declares, such as `INTERPRET QUERY (INT top_k) …` with `{"top_k": 5}`. TigerGraph's interpreted-query endpoint has always accepted them, but the tool offered no way to pass them, so an agent had to write values into the query text instead.
- **`run_installed_query` can bound a query's time and resources** — new `timeout_ms`, `size_limit_bytes`, `thread_limit`, `memory_limit_mb`, and `replica` arguments. A long-running query could previously only run within the server's default timeout, and nothing could cap what a query consumed.

### Changed

- **Minimum `pyTigerGraph` version raised to `2.0.5`** (was `2.0.4`). Earlier versions garble `run_query` parameter values that contain spaces, quotes, `&`, `%`, `#`, or non-ASCII characters.

### Fixed

- **`get_neighbors` and `get_node_degree` handle any vertex ID** — an ID containing a double quote broke the generated query, and text after the quote was run as GSQL. Vertex IDs are now escaped, and vertex and edge type names that are not valid identifiers are rejected before anything runs.

## [1.0.3] - 2026-09-14

### Added

- **Serve a subset of the tools** — `--allowed-tools` and `--blocked-tools`, or `TG_ALLOWED_TOOLS` and `TG_BLOCKED_TOOLS`, narrow the tool list a client receives. A selector is a comma-separated list of categories (`schema`, `data`, `query`, `vector`, `loading`, `utility`, `discovery`), the capabilities `read-only` or `destructive`, or individual tool names. An unrecognised selector is reported at startup rather than silently serving a short list. Serving only the tools that read cuts the tool payload an agent carries by well over half.
- **HTTP sessions can narrow the list further** — an `X-TG-Tools` header restricts a single session to a subset of what the deployment already serves. It can never widen it, so a client cannot reach a tool the deployment withheld.
- **Every tool now declares what it does** — the MCP behavioural hints `readOnlyHint`, `destructiveHint`, `idempotentHint`, and `openWorldHint` are attached to all tools, so a client can run reads without prompting and ask before anything that removes data. Tools that execute caller-supplied query text are marked destructive, since what they do depends on the text.
- **Tool-call logging** — `--log-tool-calls`, or `TG_LOG_TOOL_CALLS`, writes one line per tool call to stderr recording the tool, the MCP session, and the TigerGraph host. Off by default. A shared HTTP deployment previously kept no record of what had been run against an instance; only failures were logged, and not even with the tool name.
- **Opt-in caller identity in those lines** — `--log-caller none|profile|username`, or `TG_LOG_CALLER_IDENTITY`, chooses whether a line names the connection profile a call used, the TigerGraph account as well, or neither. It defaults to `none` and requires tool-call logging to be on — on its own it does nothing, and the server says so at startup. It is deliberately separate from turning logging on, because an account name generally identifies a person and the server should not write personal data into a deployment's logs unasked. Callers who authenticate with a token or a GSQL secret are recorded as an unknown account rather than under the placeholder username the server uses internally. Credentials and tool arguments are never logged at any setting.

## [1.0.2] - 2026-08-26

### Added

- **HTTP/SSE transport for multi-user deployments** — new `--transport stdio|streamable-http|sse` flag plus `--host`, `--port`, and `--mount-path`. One process serves many users, each MCP session owning its own TigerGraph connections so concurrent users stay isolated. Requires `uvicorn` and `starlette`.
- **Per-request credentials for HTTP/SSE** — clients send `X-TG-*` headers. The server reads the same env file and `TG_*` / `<PROFILE>_TG_*` profiles as stdio for topology and optional credentials; `X-TG-Profile` selects a profile and the other headers override its values for that session. Credentials are checked against TigerGraph when a session's connection is established, and a rejected credential never establishes a session. Failures are reported by kind: `400` when the request does not describe a reachable server, `401` for missing or rejected credentials, `502` when the server cannot be reached. `TG_HTTP_ALLOWED_PROFILES`, `TG_HTTP_VALIDATE_TIMEOUT`, and `TG_HTTP_SESSION_IDLE_TIMEOUT` tune which profiles may be named, how long the reachability check waits, and when idle session pools are reclaimed.
- **`authenticate` tool** — re-points one of the session's connections at a TigerGraph instance from inside an MCP conversation. Omitting `profile` replaces the default profile's connection; naming one replaces only that profile, leaving the session's others untouched. The credentials are checked against TigerGraph before the swap, so a bad one is reported immediately and the existing connection is left in place. HTTP/SSE only.
- **`update_query_description` / `get_query_description` tools** — attach and read human-readable descriptions for installed queries and their parameters (TigerGraph 4.0+).
- **`get_data_source_types` tool** — lists every supported data source type with its required and optional configuration keys and a worked example, so the configuration shape does not have to be guessed.
- **Data warehouse and lakehouse data sources** — `create_data_source` now accepts `snowflake`, `bigquery`, `postgresql`, `iceberg`, `kafka_v2`, and `mirrormaker` alongside the object store and Kafka types. Each takes a different configuration shape, so a rejected request comes back with the keys that type needs and an example.
- **Loading jobs can read from a data source query** — a file entry may name a `data_source` and a `query` instead of a `file_path`, loading the result of a SQL query against a warehouse.
- **`examples/multi_user_backend/` reference** — FastAPI service demonstrating one `tigergraph-mcp` subprocess and one agent per logged-in user, with an idle-session sweeper, per-user request lock, and session caps.

### Changed

- **Data source configuration keys now match what TigerGraph requires.** Several documented keys were wrong: Google Cloud Storage keys are dot-separated (`project.id`, `client.email`, `private.key.id`, `private.key`), Azure Blob takes `client.id` / `client.secret` / `tenant.id`, and Kafka takes `bootstrap.servers`. S3 requires both `access.key` and `secret.key`, including for public buckets; PostgreSQL's `port` and `db.name` are optional.
- **Data source credentials are masked in tool responses.** Reads previously returned whatever the server sent, which on TigerGraph 4.x includes stored secrets.
- **`TG_DEFAULT_PROFILE` names the default profile**, with `TG_PROFILE` kept as an alias. Omitting a tool's `profile` argument and passing `"default"` now resolve identically — to that profile, or to the unprefixed `TG_*` variables when it is unset.
- **Python 3.13 and 3.14 are supported and tested.** The minimum stays at 3.10.
- **Both the 1.x and 2.x MCP SDKs are supported.** The README's HTTP client examples now cover both, whose client APIs differ. The 2.0 SDK replaced the handler decorators with constructor callbacks; the server detects which API the installed SDK provides, so upgrading the SDK no longer breaks startup.

### Fixed

- **`azure_blob` reached the server as an unsupported type**, so creating an Azure Blob data source always failed. TigerGraph's type is `abs`, and `azure_blob` is now translated to it.
- A `type` key inside `config` no longer overrides the `data_source_type` argument when creating a data source.
- The end-to-end workflow test skips itself when no TigerGraph is reachable instead of failing, so the test suite passes on a machine or CI runner without a database.
- `list_connections` lists only profiles a call can actually select, and it and `show_connection` describe the calling session rather than the server process. In HTTP mode they reported the server's own state, so an agent could not discover which profiles it may use, and an open connection was shown with its configured values instead of the credentials the request supplied. They now also report which profile is the default and which are connected.
- `authenticate` registers its credentials under whichever profile is the default, so a tool call that omits `profile` uses them. It previously always wrote to a profile literally named `default`, which had no effect when `TG_DEFAULT_PROFILE` named another one.

### Removed

- `local` is no longer listed as a data source type. TigerGraph does not accept it — local files are loaded with `run_loading_job_with_file`. Passing it still reaches the server, which reports the types it supports.

## [1.0.1] - 2026-05-19

### Added

- **Conda installation** — `tigergraph-mcp` is now available on Anaconda.org under the `tigergraph` channel. Install with `conda install -c tigergraph tigergraph-mcp`.
- **Per-call profile routing docs** — added a README section showing how an agent can route individual tool calls to different TigerGraph environments via the `profile` argument, including a sample system prompt.

### Changed

- **Minimum `pyTigerGraph` version raised to `2.0.4`** (was `2.0.2`).

### Fixed

- Auth documentation no longer incorrectly states that a token can be obtained from the TigerGraph Admin Portal.

## [1.0.0] - 2026-04-08

### Added

- Initial release of `tigergraph-mcp` as a standalone MCP server package, using `pyTigerGraph` as the underlying TigerGraph client library.
- **`update_schema` tool** — apply incremental schema changes (add/drop vertex types, edge types, or individual attributes) for both local and global scopes.
- **`validate_schema_names` tool** — pre-validate vertex/edge/attribute names against GSQL reserved keywords and naming conflict rules before creating or updating a graph.
- **Auto token generation** — `ConnectionManager` now automatically generates an auth token when only username/password are provided and REST++ authentication is enabled, removing the need to manually configure `TG_API_TOKEN` or `TG_SECRET`.
- **Environment variable aliases** — `TG_TOKEN` is now accepted as an alias for `TG_API_TOKEN`, and `TG_GSQL_PORT` for `TG_GS_PORT`.
- **Expanded tool metadata** — added `ToolMetadata` entries for all previously unregistered tools (vector operations, loading jobs, data sources, discovery, connection management, etc.).
- **Conda build support** — `build.sh` now supports `--conda-build`, `--conda-upload`, `--conda-all`, and `--conda-forge-test` for building and validating conda packages.
- **Conda recipe** — added `tigergraph-mcp-recipe/recipe/meta.yaml` for conda-forge packaging.
- **Consistent error formatting** — all server-level exception handlers (`TigerGraphException` and generic `Exception`) now use `format_error()`, producing structured JSON output with operation name, full error message, and original arguments.
- **Error summaries include context** — `format_error()` summary now includes a truncated version of the actual error message (up to 200 chars) instead of just "Failed to \<operation\>".
