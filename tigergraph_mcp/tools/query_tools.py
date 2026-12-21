# Copyright 2025-2026 TigerGraph Inc.
# Licensed under the Apache License, Version 2.0.
# See the LICENSE file or https://www.apache.org/licenses/LICENSE-2.0
#
# Permission is granted to use, copy, modify, and distribute this software
# under the License. The software is provided "AS IS", without warranty.

"""Query operation tools for MCP."""

import json
import re
from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field
from mcp.types import Tool, TextContent

from ..tool_names import TigerGraphToolName
from ..connection_manager import get_connection
from ..response_formatter import format_success, format_error, gsql_has_error
from .gsql_text import gsql_identifier, gsql_identifier_list, gsql_string, positive_int
from pyTigerGraph.common.exception import TigerGraphException


class RunQueryToolInput(BaseModel):
    """Input schema for running an interpreted query."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_text: str = Field(
        ..., 
        description=(
            "Query text to interpret and run. Supports both GSQL and openCypher queries. "
            "For GSQL: use 'INTERPRET QUERY () FOR GRAPH <graph> { <gsql_statements> }'. "
            "For openCypher: use 'INTERPRET OPENCYPHER QUERY () FOR GRAPH <graph> { <cypher_statements> }'. "
            "The query type is auto-detected based on the INTERPRET keyword used. "
            "Example (GSQL): `INTERPRET QUERY () FOR GRAPH MyGraph { SELECT v FROM Person:v }`"
            "Example (Cypher): `INTERPRET OPENCYPHER QUERY () FOR GRAPH MyGraph { MATCH (n) RETURN n LIMIT 5 }`"
        )
    )
    params: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description=(
            "Values for the parameters declared in the query's parameter list, keyed by name. "
            "Example: query_text `INTERPRET QUERY (INT top_k) FOR GRAPH MyGraph { ... }` "
            "with params `{\"top_k\": 5}`. Use a list for SET or BAG parameters."
        ),
    )


class RunInstalledQueryToolInput(BaseModel):
    """Input schema for running an installed query."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_name: str = Field(..., description="Name of the installed query.")
    params: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Query parameters.")
    timeout_ms: Optional[int] = Field(None, description="Maximum time the query may run, in milliseconds. Omit to use the server's default.")
    size_limit_bytes: Optional[int] = Field(None, description="Maximum size of the query's response, in bytes.")
    thread_limit: Optional[int] = Field(None, description="Maximum number of threads the query may use on each node.")
    memory_limit_mb: Optional[int] = Field(None, description="Maximum memory the query may use on each node, in MB. The query stops if it exceeds this.")
    replica: Optional[int] = Field(None, description="Replica to run the query on, in a cluster with more than one replica.")


class RunInstalledQueryAsyncToolInput(RunInstalledQueryToolInput):
    """Input schema for starting an installed query in the background."""


class InstallQueryToolInput(BaseModel):
    """Input schema for installing a query."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_text: str = Field(..., description="GSQL query text to install.")


class ShowQueryToolInput(BaseModel):
    """Input schema for showing a query."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_name: str = Field(..., description="Name of the query to show.")


class GetRunningQueriesToolInput(BaseModel):
    """Input schema for listing running queries."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")


class AbortQueryToolInput(BaseModel):
    """Input schema for aborting running queries."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    request_id: Union[str, List[str]] = Field(
        ...,
        description=(
            "Request ID of the query to abort, or a list of request IDs, as listed by "
            "'get_running_queries'. Pass \"all\" to abort every query running on the graph."
        ),
    )


class GetQueryStatusToolInput(BaseModel):
    """Input schema for checking queries started in the background."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    request_id: Optional[str] = Field(None, description="Request ID returned by 'run_installed_query_async'. Omit to list every background query on the graph.")


class GetQueryResultToolInput(BaseModel):
    """Input schema for fetching the result of a background query."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    request_id: str = Field(..., description="Request ID returned by 'run_installed_query_async'.")


class InstallQueriesToolInput(BaseModel):
    """Input schema for installing created queries in the background."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_names: List[str] = Field(..., description="Names of queries that already exist on the graph. Use [\"all\"] to install every query.")
    force: bool = Field(False, description="Reinstall queries that are already installed.")


class GetQueryInstallStatusToolInput(BaseModel):
    """Input schema for checking a background install."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    request_id: str = Field(..., description="Request ID returned by 'install_queries'.")


class GetQueryStatisticsToolInput(BaseModel):
    """Input schema for query performance statistics."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    seconds: int = Field(10, description="How many recent seconds to report on, from 1 to 59.")
    segments: Optional[int] = Field(None, description="Number of latency percentile segments, from 1 to 100. Default is 10.")


class VertexRef(BaseModel):
    vertex_type: str = Field(..., description="Vertex type.")
    vertex_id: Union[str, int] = Field(..., description="Vertex ID.")


class PathFilter(BaseModel):
    type: str = Field(..., description="Vertex or edge type the condition applies to.")
    condition: str = Field(..., description="Condition on that type's attributes, such as 'amount > 100'.")


class FindShortestPathToolInput(BaseModel):
    """Input schema for finding shortest paths."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    sources: List[VertexRef] = Field(..., description="Start vertices.")
    targets: List[VertexRef] = Field(..., description="End vertices.")
    max_length: Optional[int] = Field(None, description="Longest path to consider, in hops. Default is 6.")
    all_shortest_paths: bool = Field(False, description="Return every shortest path instead of one.")
    vertex_filters: Optional[List[PathFilter]] = Field(None, description="Only pass through vertices that meet these conditions.")
    edge_filters: Optional[List[PathFilter]] = Field(None, description="Only follow edges that meet these conditions.")


class FindAllPathsToolInput(BaseModel):
    """Input schema for finding all paths."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    sources: List[VertexRef] = Field(..., description="Start vertices.")
    targets: List[VertexRef] = Field(..., description="End vertices.")
    max_length: int = Field(..., description="Longest path to consider, in hops. Keep it small: the number of paths grows quickly.")
    vertex_filters: Optional[List[PathFilter]] = Field(None, description="Only pass through vertices that meet these conditions.")
    edge_filters: Optional[List[PathFilter]] = Field(None, description="Only follow edges that meet these conditions.")


class GetQueryMetadataToolInput(BaseModel):
    """Input schema for getting query metadata."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_name: str = Field(..., description="Name of the query.")


class UpdateQueryDescriptionToolInput(BaseModel):
    """Input schema for setting a query's description and parameter descriptions."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_name: str = Field(..., description="Name of the installed query to describe.")
    query_description: str = Field(..., description="Human-readable description of what the query does.")
    parameter_descriptions: Optional[Dict[str, str]] = Field(
        default_factory=dict,
        description="Per-parameter descriptions, keyed by parameter name (e.g. {\"personId\": \"The id of the person to look up\"}).",
    )


class GetQueryDescriptionToolInput(BaseModel):
    """Input schema for reading a query's description and parameter descriptions."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_name: str = Field("all", description="Name of the query to read. Pass 'all' (default) to read descriptions for every query.")


class DropQueryToolInput(BaseModel):
    """Input schema for dropping a query."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_name: str = Field(..., description="Name of the query to drop.")


class IsQueryInstalledToolInput(BaseModel):
    """Input schema for checking if a query is installed."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    query_name: str = Field(..., description="Name of the query to check.")


class GetNeighborsToolInput(BaseModel):
    """Input schema for getting neighbors of a node."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    vertex_type: str = Field(..., description="Type of the source vertex (e.g., 'Person', 'Product').")
    vertex_id: str = Field(..., description="ID of the source vertex.")
    edge_type: Optional[str] = Field(None, description="Type of edges to traverse (e.g., 'purchased', 'friend_of'). If not provided, traverses all edge types.")
    target_vertex_type: Optional[str] = Field(None, description="Type of target vertices to return. If not provided, returns all types.")
    limit: Optional[int] = Field(None, description="Maximum number of neighbors to return.")


run_query_tool = Tool(
    name=TigerGraphToolName.RUN_QUERY,
    description=(
         "Run an interpreted query on a TigerGraph graph. Supports both GSQL and openCypher query languages. "
        "Use this for ad-hoc queries without needing to install them first.\n\n"
        
        "**Use When:**\n"
        "  • Running one-time or ad-hoc queries\n"
        "  • Testing queries before installation\n"
        "  • Simple data retrieval operations\n"
        "  • Prototyping and exploration\n\n"
        
        "**Quick Start (GSQL):**\n"
        "```json\n"
        "{\n"
        '  "query_text": "INTERPRET QUERY () FOR GRAPH MyGraph { SELECT v FROM Person:v LIMIT 5; PRINT v; }"\n'
        "}\n"
        "```\n\n"
        
        "**Quick Start (Cypher):**\n"
        "```json\n"
        "{\n"
        '  "query_text": "INTERPRET OPENCYPHER QUERY () FOR GRAPH MyGraph { MATCH (n:Person) RETURN n LIMIT 5 }"\n'
        "}\n"
        "```\n\n"
        
        "**Common Workflow:**\n"
        "1. Call 'show_graph_details' to understand the schema\n"
        "2. Write your query using vertex/edge types from schema\n"
        "3. Run with 'run_query' to test\n"
        "4. For repeated use, install with 'install_query'\n\n"
        
        "**Tips:**\n"
        "  • Query type auto-detected (GSQL vs Cypher)\n"
        "  • For frequent queries, use 'install_query' + 'run_installed_query' for better performance\n"
        "  • Always include 'FOR GRAPH' clause\n"
        "  • Use LIMIT to avoid retrieving too much data\n\n"
        
        "**Warning: Syntax Notes:**\n"
        "  • GSQL: `INTERPRET QUERY () FOR GRAPH <name> { <statements> }`\n"
        "  • Cypher: `INTERPRET OPENCYPHER QUERY () FOR GRAPH <name> { <cypher> }`\n"
        "  • Parameters: declare them in the parentheses and pass values in 'params', "
        "e.g. `INTERPRET QUERY (INT top_k) ...` with `{\"top_k\": 5}`\n\n"
        
        "**Related Tools:** run_installed_query, install_query, get_neighbors"
    ),
    inputSchema=RunQueryToolInput.model_json_schema(),
)

run_installed_query_tool = Tool(
    name=TigerGraphToolName.RUN_INSTALLED_QUERY,
    description=(
        "Run an installed GSQL query on a TigerGraph graph with parameters. "
        "Faster than interpreted queries for repeated execution.\n\n"
        
        "**Use When:**\n"
        "  • Running pre-installed, compiled queries\n"
        "  • Queries that are executed frequently\n"
        "  • Performance-critical operations\n"
        "  • Parameterized queries with different inputs\n\n"
        
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_name": "getPersonFriends",\n'
        '  "params": {"personId": "user123", "maxHops": 2}\n'
        "}\n"
        "```\n\n"
        
        "**Common Workflow:**\n"
        "1. Install query once with 'install_query'\n"
        "2. Run multiple times with 'run_installed_query' and different params\n"
        "3. Much faster than 'run_query' for repeated use\n\n"
        
        "**Tips:**\n"
        "  • Queries must be installed first with 'install_query'\n"
        "  • Use 'is_query_installed' to check if query exists\n"
        "  • Provide params as dictionary matching query signature\n"
        "  • Faster than interpreted queries\n"
        "  • For a long-running query, raise 'timeout_ms'; to cap resource use, set 'memory_limit_mb' or 'thread_limit'\n\n"
        
        "**Related Tools:** install_query, is_query_installed, show_query"
    ),
    inputSchema=RunInstalledQueryToolInput.model_json_schema(),
)

install_query_tool = Tool(
    name=TigerGraphToolName.INSTALL_QUERY,
    description=(
        "Install a GSQL query on a TigerGraph graph, compiling it for faster repeated execution.\n\n"
        
        "**Use When:**\n"
        "  • You have a query you'll run multiple times\n"
        "  • You want better query performance\n"
        "  • Creating reusable query logic\n"
        "  • Building query libraries\n\n"
        
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_text": "CREATE QUERY getPersonFriends(VERTEX<Person> p) FOR GRAPH MyGraph { ... }"\n'
        "}\n"
        "```\n\n"
        
        "**Common Workflow:**\n"
        "1. Write and test query with 'run_query' first\n"
        "2. Once working, install with 'install_query'\n"
        "3. Run with 'run_installed_query' (faster)\n\n"
        
        "**Tips:**\n"
        "  • Query text should start with 'CREATE QUERY'\n"
        "  • Installation compiles the query for better performance\n"
        "  • Can define parameters in query signature\n"
        "  • Use 'show_query' to view installed query text\n\n"
        
        "**Related Tools:** run_installed_query, drop_query, show_query"
    ),
    inputSchema=InstallQueryToolInput.model_json_schema(),
)

show_query_tool = Tool(
    name=TigerGraphToolName.SHOW_QUERY,
    description=(
        "Show the GSQL text of an installed query.\n\n"
        
        "**Use When:**\n"
        "  • Reviewing what an installed query does\n"
        "  • Debugging query behavior\n"
        "  • Understanding existing queries\n"
        "  • Documenting installed queries\n\n"
        
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_name": "getPersonFriends"\n'
        "}\n"
        "```\n\n"
        
        "**Tips:**\n"
        "  • Returns the full GSQL query text\n"
        "  • Query must be installed first\n"
        "  • Use 'is_query_installed' to check existence\n\n"
        
        "**Related Tools:** install_query, get_query_metadata, is_query_installed"
    ),
    inputSchema=ShowQueryToolInput.model_json_schema(),
)

get_query_metadata_tool = Tool(
    name=TigerGraphToolName.GET_QUERY_METADATA,
    description=(
        "Get metadata about an installed query including parameters, return type, and other details.\n\n"
        
        "**Use When:**\n"
        "  • Understanding query parameters and signature\n"
        "  • Discovering what queries are available\n"
        "  • Building query documentation\n"
        "  • Programmatic query discovery\n\n"
        
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_name": "getPersonFriends"\n'
        "}\n"
        "```\n\n"
        
        "**Tips:**\n"
        "  • Shows query parameters, types, and metadata\n"
        "  • Helps understand how to call the query\n"
        "  • Use 'show_query' to see the actual query text\n\n"
        
        "**Related Tools:** show_query, is_query_installed, run_installed_query"
    ),
    inputSchema=GetQueryMetadataToolInput.model_json_schema(),
)

update_query_description_tool = Tool(
    name=TigerGraphToolName.UPDATE_QUERY_DESCRIPTION,
    description=(
        "Set a human-readable description for an installed query and, optionally, "
        "descriptions for each of its parameters. Requires TigerGraph 4.0+.\n\n"

        "**Use When:**\n"
        "  • Documenting what an installed query does and what its parameters mean\n"
        "  • Making queries self-describing for agents and other consumers\n\n"

        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_name": "getPersonFriends",\n'
        '  "query_description": "Return the friends of a given person.",\n'
        '  "parameter_descriptions": {"personId": "ID of the person to look up"}\n'
        "}\n"
        "```\n\n"

        "**Tips:**\n"
        "  • Query must be installed first\n"
        "  • Omit 'parameter_descriptions' to set only the query-level description\n"
        "  • Read it back with 'get_query_description'\n\n"

        "**Related Tools:** get_query_description, get_query_metadata, show_query"
    ),
    inputSchema=UpdateQueryDescriptionToolInput.model_json_schema(),
)

get_query_description_tool = Tool(
    name=TigerGraphToolName.GET_QUERY_DESCRIPTION,
    description=(
        "Get the description and parameter descriptions of one or more installed "
        "queries. Requires TigerGraph 4.0+.\n\n"

        "**Use When:**\n"
        "  • Discovering what a query does and what each parameter means\n"
        "  • Building query documentation\n"
        "  • Understanding a query's parameters together with their descriptions\n\n"

        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_name": "getPersonFriends"\n'
        "}\n"
        "```\n\n"

        "**Tips:**\n"
        "  • Pass 'all' (the default) to read descriptions for every query\n"
        "  • Pair with 'get_query_metadata' to combine parameter types and descriptions\n"
        "  • Set descriptions with 'update_query_description'\n\n"

        "**Related Tools:** update_query_description, get_query_metadata, show_query"
    ),
    inputSchema=GetQueryDescriptionToolInput.model_json_schema(),
)

drop_query_tool = Tool(
    name=TigerGraphToolName.DROP_QUERY,
    description=(
        "Drop (delete) an installed query from TigerGraph.\n\n"
        
        "**Use When:**\n"
        "  • Removing queries no longer needed\n"
        "  • Cleaning up test queries\n"
        "  • Before re-installing a modified query\n\n"
        
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_name": "oldQuery"\n'
        "}\n"
        "```\n\n"
        
        "**Warning:**\n"
        "  • Permanently deletes the installed query\n"
        "  • Cannot be undone\n"
        "  • Any code calling this query will fail\n\n"
        
        "**Tips:**\n"
        "  • Use 'show_query' first to review before dropping\n"
        "  • Cannot drop queries being used by other queries\n\n"
        
        "**Related Tools:** install_query, show_query, is_query_installed"
    ),
    inputSchema=DropQueryToolInput.model_json_schema(),
)

is_query_installed_tool = Tool(
    name=TigerGraphToolName.IS_QUERY_INSTALLED,
    description=(
        "Check if a query is installed in TigerGraph without running it.\n\n"
        
        "**Use When:**\n"
        "  • Verifying query installation\n"
        "  • Before trying to run an installed query\n"
        "  • Conditional query logic\n\n"
        
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_name": "getPersonFriends"\n'
        "}\n"
        "```\n\n"
        
        "**Tips:**\n"
        "  • Returns true/false\n"
        "  • Faster than trying to run and catching errors\n"
        "  • Use before 'run_installed_query'\n\n"
        
        "**Related Tools:** install_query, run_installed_query, show_query"
    ),
    inputSchema=IsQueryInstalledToolInput.model_json_schema(),
)

get_running_queries_tool = Tool(
    name=TigerGraphToolName.GET_RUNNING_QUERIES,
    description=(
        "List the queries currently running on a graph, with the request ID of each.\n\n"

        "**Use When:**\n"
        "  • A query is taking too long and you need its request ID to abort it\n"
        "  • Checking what is running on the graph\n\n"

        "**Quick Start:**\n"
        "```json\n"
        "{}\n"
        "```\n\n"

        "**Related Tools:** abort_query, run_installed_query, run_query"
    ),
    inputSchema=GetRunningQueriesToolInput.model_json_schema(),
)

abort_query_tool = Tool(
    name=TigerGraphToolName.ABORT_QUERY,
    description=(
        "Abort running queries on a graph by request ID.\n\n"

        "**Use When:**\n"
        "  • Stopping a query that runs too long or uses too many resources\n\n"

        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "request_id": "16842763.RESTPP_1_1.1700000000000.N"\n'
        "}\n"
        "```\n\n"

        "**Tips:**\n"
        "  • Get request IDs with 'get_running_queries'\n"
        "  • Pass a list to abort several queries at once\n"
        "  • \"all\" aborts every query running on the graph, including other users' queries\n\n"

        "**Related Tools:** get_running_queries"
    ),
    inputSchema=AbortQueryToolInput.model_json_schema(),
)

run_installed_query_async_tool = Tool(
    name=TigerGraphToolName.RUN_INSTALLED_QUERY_ASYNC,
    description=(
        "Start an installed GSQL query in the background and return its request ID at once, "
        "without waiting for the result.\n\n"
        "**Use When:**\n"
        "  • The query may run for a long time\n"
        "  • You want to check on the query or stop it while it runs\n\n"
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_name": "pageRank",\n'
        '  "params": {"maxIter": 20}\n'
        "}\n"
        "```\n\n"
        "**Next Steps:** check progress with 'get_query_status', fetch the result with "
        "'get_query_result', or stop the query with 'abort_query'.\n\n"
        "**Related Tools:** run_installed_query, get_query_status, get_query_result, abort_query"
    ),
    inputSchema=RunInstalledQueryAsyncToolInput.model_json_schema(),
)

get_query_status_tool = Tool(
    name=TigerGraphToolName.GET_QUERY_STATUS,
    description=(
        "Check queries started with 'run_installed_query_async': running, success, timeout or aborted.\n\n"
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "request_id": "16842763.RESTPP_1_1.1700000000000.N"\n'
        "}\n"
        "```\n\n"
        "**Related Tools:** get_query_result, abort_query, run_installed_query_async"
    ),
    inputSchema=GetQueryStatusToolInput.model_json_schema(),
)

get_query_result_tool = Tool(
    name=TigerGraphToolName.GET_QUERY_RESULT,
    description=(
        "Fetch the result of a query started with 'run_installed_query_async', once it has finished.\n\n"
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "request_id": "16842763.RESTPP_1_1.1700000000000.N"\n'
        "}\n"
        "```\n\n"
        "**Related Tools:** get_query_status, run_installed_query_async"
    ),
    inputSchema=GetQueryResultToolInput.model_json_schema(),
)

install_queries_tool = Tool(
    name=TigerGraphToolName.INSTALL_QUERIES,
    description=(
        "Install queries that already exist on the graph, in the background, and return a request ID at once. "
        "Use it when installing takes long. Requires TigerGraph 4.1 or later.\n\n"
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "query_names": ["getPersonFriends", "pageRank"]\n'
        "}\n"
        "```\n\n"
        "**Tips:**\n"
        "  • To create and install one query in a single step, use 'install_query'\n"
        "  • Check progress with 'get_query_install_status'\n\n"
        "**Related Tools:** get_query_install_status, install_query, run_installed_query"
    ),
    inputSchema=InstallQueriesToolInput.model_json_schema(),
)

get_query_install_status_tool = Tool(
    name=TigerGraphToolName.GET_QUERY_INSTALL_STATUS,
    description=(
        "Check a background install started with 'install_queries'. The overall state can be SUCCESS "
        "even when some queries failed, so check the state of each query.\n\n"
        "**Related Tools:** install_queries"
    ),
    inputSchema=GetQueryInstallStatusToolInput.model_json_schema(),
)

get_query_statistics_tool = Tool(
    name=TigerGraphToolName.GET_QUERY_STATISTICS,
    description=(
        "Get recent performance of each query endpoint on a graph: completed requests, queries per second "
        "and latency percentiles. Returns nothing when no query ran in the period.\n\n"
        "**Use When:**\n"
        "  • Finding which queries are slow\n"
        "  • Checking load before running a heavy query\n\n"
        "**Related Tools:** get_running_queries, abort_query"
    ),
    inputSchema=GetQueryStatisticsToolInput.model_json_schema(),
)

find_shortest_path_tool = Tool(
    name=TigerGraphToolName.FIND_SHORTEST_PATH,
    description=(
        "Find the shortest path between source and target vertices.\n\n"
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "sources": [{"vertex_type": "Person", "vertex_id": "alice"}],\n'
        '  "targets": [{"vertex_type": "Person", "vertex_id": "bob"}],\n'
        '  "max_length": 4\n'
        "}\n"
        "```\n\n"
        "**Tips:**\n"
        "  • The result lists the vertices and edges on the path(s), not in path order\n"
        "  • Use filters to keep the path to certain vertices or edges\n\n"
        "**Related Tools:** find_all_paths, get_neighbors"
    ),
    inputSchema=FindShortestPathToolInput.model_json_schema(),
)

find_all_paths_tool = Tool(
    name=TigerGraphToolName.FIND_ALL_PATHS,
    description=(
        "Find all paths, up to a maximum length, between source and target vertices. "
        "Paths may include loops.\n\n"
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "sources": [{"vertex_type": "Account", "vertex_id": "a1"}],\n'
        '  "targets": [{"vertex_type": "Account", "vertex_id": "a9"}],\n'
        '  "max_length": 3\n'
        "}\n"
        "```\n\n"
        "**Tips:**\n"
        "  • Keep max_length small; the number of paths grows quickly\n"
        "  • The result lists the vertices and edges on the paths, not in path order\n\n"
        "**Related Tools:** find_shortest_path, get_neighbors"
    ),
    inputSchema=FindAllPathsToolInput.model_json_schema(),
)

get_neighbors_tool = Tool(
    name=TigerGraphToolName.GET_NEIGHBORS,
    description=(
        "Get neighbor vertices connected to a source vertex via edges. "
        "Useful for 1-hop graph traversal to find connected entities.\n\n"
        
        "**Use When:**\n"
        "  • Finding vertices directly connected to a vertex\n"
        "  • 1-hop traversal (immediate neighbors)\n"
        "  • Discovering relationships\n"
        "  • Building recommendation lists\n\n"
        
        "**Quick Start:**\n"
        "```json\n"
        "{\n"
        '  "vertex_type": "Person",\n'
        '  "vertex_id": "user123",\n'
        '  "edge_type": "FOLLOWS"\n'
        "}\n"
        "```\n\n"
        
        "**Common Workflow:**\n"
        "1. Have a source vertex ID\n"
        "2. Call 'get_neighbors' with vertex info\n"
        "3. Optionally filter by edge type\n"
        "4. Receive list of connected vertices\n\n"
        
        "**Tips:**\n"
        "  • Simpler than writing a query for 1-hop traversal\n"
        "  • Can filter by edge type (e.g., only 'FOLLOWS' edges)\n"
        "  • Can specify target vertex type\n"
        "  • For multi-hop traversal, use 'run_query' instead\n\n"
        
        "**Examples:**\n"
        "  • Find friends: edge_type='FRIENDS'\n"
        "  • Find purchases: edge_type='PURCHASED', target_vertex_type='Product'\n"
        "  • Find all connections: omit edge_type\n\n"
        
        "**Related Tools:** get_node_edges, run_query, add_edge"
    ),
    inputSchema=GetNeighborsToolInput.model_json_schema(),
)


async def run_query(
    query_text: str,
    params: Optional[Dict[str, Any]] = None,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Run an interpreted query.
    
    Supports both GSQL and openCypher queries. The query type is auto-detected
    based on the INTERPRET keyword used in the query text.
    
    Args:
        query_text: The query text to run. Must include the full INTERPRET wrapper:
            - GSQL: INTERPRET QUERY () FOR GRAPH <graph> { <statements> }
            - openCypher: INTERPRET OPENCYPHER QUERY () FOR GRAPH <graph> { <statements> }
        params: Optional values for the parameters declared in the query.
        graph_name: Optional graph name.
    """
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        
        # Auto-detect query type from the query text
        query_upper = query_text.strip().upper()
        if "OPENCYPHER" in query_upper:
            query_type = "openCypher"
        else:
            query_type = "GSQL"
        
        result = await conn.runInterpretedQuery(query_text, params or None)
        
        return format_success(
            operation="run_query",
            summary=f"Success: {query_type} query executed successfully",
            data={
                "query_type": query_type,
                "parameters": params or {},
                "result": result,
                "query_text_preview": query_text[:200] + "..." if len(query_text) > 200 else query_text
            },
            suggestions=[
                "Tip: For better performance: install the query with 'install_query' and use 'run_installed_query'",
                "Interpreted queries are slower but good for ad-hoc exploration",
                "View installed queries: show_graph_details()"
            ],
            metadata={
                "graph_name": conn.graphname,
                "execution_mode": "interpreted"
            }
        )
    except TigerGraphException as e:
        error_msg = e.message if hasattr(e, 'message') else str(e)
        error_code = f" (Code: {e.code})" if hasattr(e, 'code') and e.code else ""
        return format_error(
            operation="run_query",
            error=Exception(f"{error_msg}{error_code}"),
            context={
                "query_type": "GSQL/openCypher",
                "parameters": params or {},
                "graph_name": graph_name or "default"
            }
        )
    except Exception as e:
        return format_error(
            operation="run_query",
            error=e,
            context={
                "graph_name": graph_name or "default"
            }
        )


async def run_installed_query(
    query_name: str,
    params: Optional[Dict[str, Any]] = None,
    timeout_ms: Optional[int] = None,
    size_limit_bytes: Optional[int] = None,
    thread_limit: Optional[int] = None,
    memory_limit_mb: Optional[int] = None,
    replica: Optional[int] = None,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Run an installed query, optionally bounding its time and resources."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        kwargs = _query_limits(timeout_ms, size_limit_bytes, thread_limit,
                               memory_limit_mb, replica)
        result = await conn.runInstalledQuery(query_name, params or {}, **kwargs)
        
        return format_success(
            operation="run_installed_query",
            summary=f"Success: Query '{query_name}' executed successfully",
            data={
                "query_name": query_name,
                "parameters": params or {},
                "result": result
            },
            suggestions=[
                f"View query details: show_query(query_name='{query_name}')",
                f"Get metadata: get_query_metadata(query_name='{query_name}')",
                "Tip: Installed queries are much faster than interpreted queries"
            ],
            metadata={
                "graph_name": conn.graphname,
                "execution_mode": "installed"
            }
        )
    except Exception as e:
        return format_error(
            operation="run_installed_query",
            error=e,
            context={
                "query_name": query_name,
                "parameters": params or {},
                "graph_name": graph_name or "default"
            }
        )


def _query_limits(timeout_ms, size_limit_bytes, thread_limit, memory_limit_mb, replica):
    """Map the limit arguments to runInstalledQuery keywords, validating each."""
    limits = {
        "timeout": (timeout_ms, "timeout_ms"),
        "sizeLimit": (size_limit_bytes, "size_limit_bytes"),
        "threadLimit": (thread_limit, "thread_limit"),
        "memoryLimit": (memory_limit_mb, "memory_limit_mb"),
        "replica": (replica, "replica"),
    }
    return {
        key: positive_int(value, name)
        for key, (value, name) in limits.items()
        if value is not None
    }


async def run_installed_query_async(
    query_name: str,
    params: Optional[Dict[str, Any]] = None,
    timeout_ms: Optional[int] = None,
    size_limit_bytes: Optional[int] = None,
    thread_limit: Optional[int] = None,
    memory_limit_mb: Optional[int] = None,
    replica: Optional[int] = None,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Start an installed query in the background and return its request ID."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        kwargs = _query_limits(timeout_ms, size_limit_bytes, thread_limit,
                               memory_limit_mb, replica)
        # Detached mode is only documented for POST.
        request_id = await conn.runInstalledQuery(
            query_name, params or {}, runAsync=True, usePost=True, **kwargs)
        return format_success(
            operation="run_installed_query_async",
            summary=f"Started query '{query_name}' in the background",
            data={"query_name": query_name, "parameters": params or {},
                  "request_id": request_id},
            suggestions=[
                f"Check progress: get_query_status(request_id='{request_id}')",
                f"Fetch the result when done: get_query_result(request_id='{request_id}')",
                f"Stop it: abort_query(request_id='{request_id}')",
            ],
            metadata={"graph_name": conn.graphname, "execution_mode": "detached"},
        )
    except Exception as e:
        return format_error(
            operation="run_installed_query_async",
            error=e,
            context={
                "query_name": query_name,
                "parameters": params or {},
                "graph_name": graph_name or "default",
            },
        )


_CREATE_QUERY_RE = re.compile(
    r"\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:DISTRIBUTED\s+)?QUERY\s+([A-Za-z_]\w*)",
    re.IGNORECASE,
)


_USE_GRAPH_RE = re.compile(r"^\s*USE\s+GRAPH\b", re.IGNORECASE)
_FOR_GRAPH_RE = re.compile(r"\bFOR\s+GRAPH\s+([A-Za-z_]\w*)", re.IGNORECASE)
# GSQL returns these as output instead of raising. A query with type or syntax
# errors is kept only as a draft, which cannot be installed.
_GSQL_FAILURE_RE = re.compile(
    r"^\s*Error:|Semantic Check Fails|Saved as draft query",
    re.IGNORECASE | re.MULTILINE,
)


def _with_graph(query_text: str, default_graph: Optional[str]) -> str:
    """Prefix ``USE GRAPH`` unless the text selects a graph itself.

    GSQL runs a statement in no graph unless one is selected, and then rejects
    CREATE QUERY even when the statement says FOR GRAPH.
    """
    if _USE_GRAPH_RE.match(query_text):
        return query_text
    match = _FOR_GRAPH_RE.search(query_text)
    graph = match.group(1) if match else default_graph
    return f"USE GRAPH {graph}\n{query_text}" if graph else query_text


def _extract_query_name(query_text: str) -> Optional[str]:
    """Name from the first ``CREATE [OR REPLACE] [DISTRIBUTED] QUERY <name>``, or None."""
    match = _CREATE_QUERY_RE.search(query_text)
    return match.group(1) if match else None


async def install_query(
    query_text: str,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Install a query."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.gsql(_with_graph(query_text, conn.graphname))
        result_str = str(result) if result else ""

        # Try to extract query name from query_text. This only labels the
        # response: the query has already been sent, so a statement we cannot
        # parse must never turn a successful creation into an error.
        query_name = _extract_query_name(query_text) or "unknown"

        if gsql_has_error(result_str) or _GSQL_FAILURE_RE.search(result_str):
            return format_error(
                operation="install_query",
                error=TigerGraphException(result_str),
                context={
                    "query_name": query_name if query_name != "unknown" else None,
                    "graph_name": conn.graphname,
                },
                suggestions=[
                    "Check the query syntax for errors",
                    "Ensure all referenced vertex/edge types exist: show_graph_details()",
                    "Verify attribute names match the schema",
                ],
            )

        return format_success(
            operation="install_query",
            summary="Success: Query installed successfully",
            data={
                "result": result_str,
                "query_name": query_name if query_name != "unknown" else None,
            },
            suggestions=[
                f"Run the query: run_installed_query(query_name='{query_name}')" if query_name != "unknown" else "Run your query: run_installed_query(...)",
                "List all queries: show_graph_details()",
                "Tip: Installed queries are compiled and much faster than interpreted",
            ],
            metadata={
                "graph_name": conn.graphname,
                "operation_type": "DDL",
            },
        )
    except Exception as e:
        return format_error(
            operation="install_query",
            error=e,
            context={"graph_name": graph_name or "default"},
        )


async def show_query(
    query_name: str,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Show a query."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.showQuery(query_name)
        
        return format_success(
            operation="show_query",
            summary=f"Success: Query '{query_name}' details retrieved",
            data={
                "query_name": query_name,
                "query_code": result
            },
            suggestions=[
                f"Run the query: run_installed_query(query_name='{query_name}')",
                f"Get metadata: get_query_metadata(query_name='{query_name}')",
                f"Delete query: drop_query(query_name='{query_name}')"
            ],
            metadata={"graph_name": conn.graphname}
        )
    except Exception as e:
        return format_error(
            operation="show_query",
            error=e,
            context={
                "query_name": query_name,
                "graph_name": graph_name or "default"
            }
        )


async def get_query_metadata(
    query_name: str,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Get query metadata."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.getQueryMetadata(query_name)
        
        return format_success(
            operation="get_query_metadata",
            summary=f"Success: Query metadata retrieved for '{query_name}'",
            data={
                "query_name": query_name,
                "metadata": result
            },
            suggestions=[
                f"View query code: show_query(query_name='{query_name}')",
                f"Run the query: run_installed_query(query_name='{query_name}')",
                "Tip: Metadata includes parameters, return types, and other details"
            ],
            metadata={"graph_name": conn.graphname}
        )
    except Exception as e:
        return format_error(
            operation="get_query_metadata",
            error=e,
            context={
                "query_name": query_name,
                "graph_name": graph_name or "default"
            }
        )


async def update_query_description(
    query_name: str,
    query_description: str,
    parameter_descriptions: Optional[Dict[str, str]] = None,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Set a query's description and parameter descriptions."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.updateQueryDescription(
            query_name, query_description, parameter_descriptions or {}
        )

        return format_success(
            operation="update_query_description",
            summary=f"Success: Description updated for query '{query_name}'",
            data={
                "query_name": query_name,
                "query_description": query_description,
                "parameter_descriptions": parameter_descriptions or {},
                "result": result,
            },
            suggestions=[
                f"Read it back: get_query_description(query_name='{query_name}')",
                f"View parameter types: get_query_metadata(query_name='{query_name}')",
            ],
            metadata={"graph_name": conn.graphname}
        )
    except Exception as e:
        return format_error(
            operation="update_query_description",
            error=e,
            context={
                "query_name": query_name,
                "graph_name": graph_name or "default"
            }
        )


async def get_query_description(
    query_name: str = "all",
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Get a query's description and parameter descriptions."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.getQueryDescription(query_name)

        return format_success(
            operation="get_query_description",
            summary=f"Success: Query description retrieved for '{query_name}'",
            data={
                "query_name": query_name,
                "descriptions": result,
            },
            suggestions=[
                f"Set/update it: update_query_description(query_name='{query_name}', query_description='...')",
                f"View parameter types: get_query_metadata(query_name='{query_name}')",
            ],
            metadata={"graph_name": conn.graphname}
        )
    except Exception as e:
        return format_error(
            operation="get_query_description",
            error=e,
            context={
                "query_name": query_name,
                "graph_name": graph_name or "default"
            }
        )


async def drop_query(
    query_name: str,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Drop (delete) an installed query."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.dropQueries(query_name)
        result_str = result.get("message", str(result))

        return format_success(
            operation="drop_query",
            summary=f"Success: Query '{query_name}' dropped successfully",
            data={
                "query_name": query_name,
                "result": result_str,
            },
            suggestions=[
                "Warning: This operation is permanent and cannot be undone",
                f"Verify deletion: is_query_installed(query_name='{query_name}')",
                "List remaining queries: show_graph_details()",
            ],
            metadata={
                "graph_name": conn.graphname,
                "destructive": True,
            },
        )
    except Exception as e:
        return format_error(
            operation="drop_query",
            error=e,
            context={
                "query_name": query_name,
                "graph_name": graph_name or "default",
            },
        )


async def is_query_installed(
    query_name: str,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Check if a query is installed."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        # Try to get query metadata - if it succeeds, the query exists
        try:
            result = await conn.getQueryMetadata(query_name)
            installed = True
        except Exception:
            installed = False
        
        if installed:
            return format_success(
                operation="is_query_installed",
                summary=f"Success: Query '{query_name}' IS installed",
                data={
                    "query_name": query_name,
                    "installed": True
                },
                suggestions=[
                    f"Run the query: run_installed_query(query_name='{query_name}')",
                    f"View details: show_query(query_name='{query_name}')",
                    f"Get metadata: get_query_metadata(query_name='{query_name}')"
                ],
                metadata={"graph_name": conn.graphname}
            )
        else:
            return format_success(
                operation="is_query_installed",
                summary=f"Error: Query '{query_name}' is NOT installed",
                data={
                    "query_name": query_name,
                    "installed": False
                },
                suggestions=[
                    f"Install it: install_query(query_text='CREATE QUERY {query_name} ...')",
                    "List all installed queries: show_graph_details()"
                ],
                metadata={"graph_name": conn.graphname}
            )
    except Exception as e:
        return format_error(
            operation="is_query_installed",
            error=e,
            context={
                "query_name": query_name,
                "graph_name": graph_name or "default"
            }
        )


async def get_neighbors(
    vertex_type: str,
    vertex_id: str,
    edge_type: Optional[str] = None,
    target_vertex_type: Optional[str] = None,
    limit: Optional[int] = None,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Get neighbor vertices connected to a source vertex."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)

        # Values go in as escaped literals and type names are validated, so
        # caller input can never change the shape of the generated query.
        seed_type = gsql_identifier(vertex_type, "vertex_type")
        if edge_type:
            edge_pattern = f"(({'|'.join(gsql_identifier_list(edge_type, 'edge_type'))}):e)"
        else:
            edge_pattern = "(ANY:e)"
        if target_vertex_type:
            target_pattern = f"{gsql_identifier(target_vertex_type, 'target_vertex_type')}:t"
        else:
            target_pattern = "ANY:t"
        limit_clause = f"LIMIT {positive_int(limit, 'limit')}" if limit else ""

        query = f"""
        INTERPRET QUERY () FOR GRAPH {conn.graphname} {{
            SetAccum<VERTEX> @@seeds;

            @@seeds += to_vertex({gsql_string(vertex_id)}, "{seed_type}");
            src = {{@@seeds}};
            neighbors = SELECT t FROM src:s -{edge_pattern}- {target_pattern}
                     {limit_clause};
            PRINT neighbors;
        }}
        """
        result = await conn.runInterpretedQuery(query)

        neighbors = []
        if result and len(result) > 0:
            neighbors = result[0].get("neighbors", [])

        return format_success(
            operation="get_neighbors",
            summary=f"Found {len(neighbors)} neighbor(s) of '{vertex_id}'",
            data={
                "neighbors": neighbors,
                "count": len(neighbors)
            },
            suggestions=[
                f"View source node: get_node(vertex_type='{vertex_type}', vertex_id='{vertex_id}')",
                f"View all edges: get_node_edges(vertex_type='{vertex_type}', vertex_id='{vertex_id}')",
                "Tip: Use edge_type and target_vertex_type to filter results"
            ],
            metadata={
                "graph_name": conn.graphname,
                "query_type": "GSQL_interpreted"
            }
        )
    except TigerGraphException as e:
        error_msg = e.message if hasattr(e, 'message') else str(e)
        error_code = f" (Code: {e.code})" if hasattr(e, 'code') and e.code else ""
        return format_error(
            operation="get_neighbors",
            error=Exception(f"{error_msg}{error_code}"),
            context={
                "vertex_type": vertex_type,
                "vertex_id": vertex_id,
                "edge_type": edge_type,
                "target_vertex_type": target_vertex_type,
                "graph_name": graph_name or "default"
            }
        )
    except Exception as e:
        return format_error(
            operation="get_neighbors",
            error=e,
            context={
                "vertex_type": vertex_type,
                "vertex_id": vertex_id,
                "graph_name": graph_name or "default"
            }
        )



def _results(response: Any) -> Any:
    """The ``results`` part of a REST++ response, or the response itself."""
    if isinstance(response, dict) and "results" in response:
        return response["results"]
    return response


def _as_list(value: Any) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


async def get_running_queries(
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """List the queries running on a graph."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        queries = _as_list(_results(await conn.getRunningQueries()))

        return format_success(
            operation="get_running_queries",
            summary=f"{len(queries)} running quer{'y' if len(queries) == 1 else 'ies'} on graph '{conn.graphname}'",
            data={"queries": queries, "count": len(queries)},
            suggestions=[s for s in [
                "Abort a query: abort_query(request_id='<requestid>')" if queries else None,
            ] if s is not None],
            metadata={"graph_name": conn.graphname},
        )
    except Exception as e:
        return format_error(
            operation="get_running_queries",
            error=e,
            context={"graph_name": graph_name or "default"},
        )


async def abort_query(
    request_id: Union[str, List[str]],
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Abort running queries by request ID, or all of them with "all"."""
    try:
        # Without a request ID, TigerGraph aborts every running query on the
        # graph. That must only happen when "all" is asked for explicitly.
        ids = [request_id] if isinstance(request_id, str) else list(request_id or [])
        ids = [str(i).strip() for i in ids]
        if not ids or any(not i for i in ids):
            raise ValueError(
                "request_id must name at least one query; use 'get_running_queries' to find it, "
                "or pass \"all\" to abort every running query"
            )
        if "all" in ids and len(ids) > 1:
            raise ValueError("\"all\" cannot be combined with other request IDs")

        conn = get_connection(profile=profile, graph_name=graph_name)

        # The endpoint takes a single request ID per call.
        results, failed = [], []
        for rid in dict.fromkeys(ids):
            try:
                results.append({"request_id": rid, "result": _results(await conn.abortQuery(request_id=rid))})
            except Exception as e:
                failed.append({"request_id": rid, "error": str(e)})

        if not results:
            raise Exception("; ".join(f"{f['request_id']}: {f['error']}" for f in failed))

        target = "all running queries" if ids == ["all"] else ", ".join(r["request_id"] for r in results)
        data = {"results": results}
        if failed:
            data["failed"] = failed
        return format_success(
            operation="abort_query",
            summary=(
                f"Abort requested for {target} on graph '{conn.graphname}'"
                + (f"; {len(failed)} failed" if failed else "")
            ),
            data=data,
            suggestions=[
                "Check what is still running: get_running_queries()",
            ],
            metadata={"graph_name": conn.graphname},
        )
    except Exception as e:
        return format_error(
            operation="abort_query",
            error=e,
            context={"request_id": request_id, "graph_name": graph_name or "default"},
        )


def _vertex_pairs(vertices: Any, what: str) -> List[tuple]:
    """(type, id) pairs from a list of {"vertex_type", "vertex_id"} items."""
    pairs = []
    for v in _as_list(vertices):
        if isinstance(v, BaseModel):
            v = v.model_dump()
        vtype, vid = (v or {}).get("vertex_type"), (v or {}).get("vertex_id")
        if not vtype or vid is None or vid == "":
            raise ValueError(f"Each of {what} needs 'vertex_type' and 'vertex_id'")
        pairs.append((gsql_identifier(vtype, "vertex_type"), vid))
    if not pairs:
        raise ValueError(f"{what} must name at least one vertex")
    return pairs


def _path_filters(filters: Any) -> Optional[List[Dict[str, str]]]:
    result = []
    for f in _as_list(filters):
        if isinstance(f, BaseModel):
            f = f.model_dump()
        if not (f or {}).get("type") or not (f or {}).get("condition"):
            raise ValueError("Each filter needs 'type' and 'condition'")
        result.append({"type": f["type"], "condition": f["condition"]})
    return result or None


def _path_summary(result: Any) -> Dict[str, Any]:
    """Vertex and edge counts of a path result, where the shape allows."""
    vertices = edges = 0
    for item in _as_list(result):
        if isinstance(item, dict):
            vertices += len(item.get("vertices", []) or [])
            edges += len(item.get("edges", []) or [])
    return {"vertex_count": vertices, "edge_count": edges}


async def get_query_status(
    request_id: Optional[str] = None,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Status of queries started in detached mode."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.checkQueryStatus(request_id.strip() if request_id else "")
        return format_success(
            operation="get_query_status",
            summary=(
                f"Status of query '{request_id}'" if request_id
                else f"Status of background queries on graph '{conn.graphname}'"
            ),
            data={"status": result},
            suggestions=[
                "When a query shows 'success', fetch it with get_query_result(request_id=...)",
            ],
            metadata={"graph_name": conn.graphname},
        )
    except Exception as e:
        return format_error(
            operation="get_query_status",
            error=e,
            context={"request_id": request_id, "graph_name": graph_name or "default"},
        )


async def get_query_result(
    request_id: str,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Result of a query started in detached mode."""
    try:
        if not request_id or not str(request_id).strip():
            raise ValueError("request_id must not be empty")
        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.getQueryResult(str(request_id).strip())
        return format_success(
            operation="get_query_result",
            summary=f"Result of query '{request_id}'",
            data={"request_id": request_id, "result": result},
            metadata={"graph_name": conn.graphname},
        )
    except Exception as e:
        return format_error(
            operation="get_query_result",
            error=e,
            context={"request_id": request_id, "graph_name": graph_name or "default"},
            suggestions=[
                "A query that is still running has no result yet: check get_query_status(request_id=...)",
                "Results are only kept for queries started with run_installed_query_async",
            ],
        )


async def install_queries(
    query_names: List[str],
    force: bool = False,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Start installing existing queries in the background."""
    try:
        names = [str(n).strip() for n in _as_list(query_names)]
        if not names or any(not n for n in names):
            raise ValueError("query_names must name at least one query, or [\"all\"]")
        if names != ["all"] and names != ["*"]:
            names = [gsql_identifier(n, "query name") for n in names]

        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.installQueries(names, flag="-force" if force else None, wait=False)
        request_id = result.get("requestId") if isinstance(result, dict) else None

        return format_success(
            operation="install_queries",
            summary=(
                f"Started installing {', '.join(names)}" if request_id
                else f"Install of {', '.join(names)} returned"
            ),
            data={"query_names": names, "request_id": request_id, "result": result},
            suggestions=[s for s in [
                f"Check progress: get_query_install_status(request_id='{request_id}')" if request_id else None,
            ] if s is not None],
            metadata={"graph_name": conn.graphname},
        )
    except Exception as e:
        return format_error(
            operation="install_queries",
            error=e,
            context={"query_names": query_names, "graph_name": graph_name or "default"},
        )


async def get_query_install_status(
    request_id: str,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Status of a background query install."""
    try:
        if not request_id or not str(request_id).strip():
            raise ValueError("request_id must not be empty")
        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.getQueryInstallationStatus(str(request_id).strip())
        return format_success(
            operation="get_query_install_status",
            summary=f"Install status of request '{request_id}'",
            data={"request_id": request_id, "status": result},
            suggestions=["Check each query's own state: the overall state can be SUCCESS while some failed"],
            metadata={"graph_name": conn.graphname},
        )
    except Exception as e:
        return format_error(
            operation="get_query_install_status",
            error=e,
            context={"request_id": request_id, "graph_name": graph_name or "default"},
        )


async def get_query_statistics(
    seconds: int = 10,
    segments: Optional[int] = None,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Recent per-endpoint query performance."""
    try:
        # Kept under 60, the stricter of the limits the documented versions give.
        seconds = positive_int(seconds, "seconds")
        if seconds > 59:
            raise ValueError(f"Invalid seconds '{seconds}': must be between 1 and 59.")
        kwargs = {"seconds": seconds}
        if segments is not None:
            segments = positive_int(segments, "segments")
            if segments > 100:
                raise ValueError(f"Invalid segments '{segments}': must be between 1 and 100.")
            kwargs["segments"] = segments

        conn = get_connection(profile=profile, graph_name=graph_name)
        result = await conn.getStatistics(**kwargs)
        endpoints = len(result) if isinstance(result, dict) else 0
        return format_success(
            operation="get_query_statistics",
            summary=(
                f"Statistics for {endpoints} endpoint(s) over the last {seconds} seconds" if endpoints
                else f"No queries ran in the last {seconds} seconds"
            ),
            data={"seconds": seconds, "statistics": result},
            metadata={"graph_name": conn.graphname},
        )
    except Exception as e:
        return format_error(
            operation="get_query_statistics",
            error=e,
            context={"graph_name": graph_name or "default"},
        )


async def _find_paths(operation, sources, targets, max_length, vertex_filters, edge_filters,
                      profile, graph_name, **extra) -> List[TextContent]:
    try:
        src = _vertex_pairs(sources, "sources")
        tgt = _vertex_pairs(targets, "targets")
        if max_length is not None:
            max_length = positive_int(max_length, "max_length")
        vfilters = _path_filters(vertex_filters)
        efilters = _path_filters(edge_filters)

        conn = get_connection(profile=profile, graph_name=graph_name)
        if operation == "find_shortest_path":
            result = await conn.shortestPath(
                src, tgt, maxLength=max_length, vertexFilters=vfilters,
                edgeFilters=efilters, allShortestPaths=extra.get("all_shortest_paths", False))
        else:
            result = await conn.allPaths(
                src, tgt, maxLength=max_length, vertexFilters=vfilters, edgeFilters=efilters)

        counts = _path_summary(result)
        found = counts["vertex_count"] > 0
        return format_success(
            operation=operation,
            summary=(
                f"Found path(s) through {counts['vertex_count']} vertices and {counts['edge_count']} edges"
                if found else "No path found within the given length"
            ),
            data={"result": result, **counts},
            suggestions=[s for s in [
                None if found else "Try a larger max_length, or check the vertex IDs with get_node",
            ] if s is not None],
            metadata={"graph_name": conn.graphname},
        )
    except Exception as e:
        return format_error(
            operation=operation,
            error=e,
            context={"max_length": max_length, "graph_name": graph_name or "default"},
        )


async def find_shortest_path(
    sources: List[Dict[str, Any]],
    targets: List[Dict[str, Any]],
    max_length: Optional[int] = None,
    all_shortest_paths: bool = False,
    vertex_filters: Optional[List[Dict[str, str]]] = None,
    edge_filters: Optional[List[Dict[str, str]]] = None,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Shortest path(s) between vertex sets."""
    return await _find_paths(
        "find_shortest_path", sources, targets, max_length, vertex_filters, edge_filters,
        profile, graph_name, all_shortest_paths=all_shortest_paths)


async def find_all_paths(
    sources: List[Dict[str, Any]],
    targets: List[Dict[str, Any]],
    max_length: int,
    vertex_filters: Optional[List[Dict[str, str]]] = None,
    edge_filters: Optional[List[Dict[str, str]]] = None,
    profile: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """All paths up to a length between vertex sets."""
    if max_length is None:
        return format_error(
            operation="find_all_paths",
            error=ValueError("max_length is required"),
            context={"graph_name": graph_name or "default"},
        )
    return await _find_paths(
        "find_all_paths", sources, targets, max_length, vertex_filters, edge_filters,
        profile, graph_name)
