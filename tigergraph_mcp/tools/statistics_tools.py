# Copyright 2025-2026 TigerGraph Inc.
# Licensed under the Apache License, Version 2.0.
# See the LICENSE file or https://www.apache.org/licenses/LICENSE-2.0
#
# Permission is granted to use, copy, modify, and distribute this software
# under the License. The software is provided "AS IS", without warranty.

"""Statistics tools for MCP."""

import re
from typing import List, Literal, Optional
from pydantic import BaseModel, Field
from mcp.types import Tool, TextContent

from ..tool_names import TigerGraphToolName
from ..connection_manager import get_connection
from ..response_formatter import format_success, format_error
from .gsql_text import gsql_identifier, gsql_identifier_list, gsql_string
from pyTigerGraph.common.exception import TigerGraphException


_VERSION_RE = re.compile(r"\d+\.\d+\.\d+")


class GetVertexCountToolInput(BaseModel):
    """Input schema for getting vertex count."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    vertex_type: Optional[str] = Field(None, description="Type of vertices to count. If not provided, counts all types.")
    realtime: bool = Field(False, description="Count the latest data. By default the count may be up to 30 seconds old.")


class GetEdgeCountToolInput(BaseModel):
    """Input schema for getting edge count."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    edge_type: Optional[str] = Field(None, description="Type of edges to count. If not provided, counts all types.")


class GetServerInfoToolInput(BaseModel):
    """Input schema for server information."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")


class GetNodeDegreeToolInput(BaseModel):
    """Input schema for getting node degree."""
    profile: Optional[str] = Field(None, description="Connection profile name. Omit to use the active default profile. Use 'list_connections' to see available profiles.")
    graph_name: Optional[str] = Field(None, description="Name of the graph. If not provided, uses default connection.")
    vertex_type: str = Field(..., description="Type of the vertex.")
    vertex_id: str = Field(..., description="ID of the vertex.")
    edge_type: Optional[str] = Field(None, description="Type of edges to count. If not provided, counts all edge types.")
    direction: Literal["outgoing", "incoming", "both"] = Field("both", description="Direction of edges: 'outgoing', 'incoming', or 'both'.")


get_server_info_tool = Tool(
    name=TigerGraphToolName.GET_SERVER_INFO,
    description=(
        "Check that the TigerGraph server is reachable and report its version and the versions "
        "of its components. Useful before relying on a feature that needs a recent version."
    ),
    inputSchema=GetServerInfoToolInput.model_json_schema(),
)

get_vertex_count_tool = Tool(
    name=TigerGraphToolName.GET_VERTEX_COUNT,
    description="Get the count of vertices in a TigerGraph graph.",
    inputSchema=GetVertexCountToolInput.model_json_schema(),
)

get_edge_count_tool = Tool(
    name=TigerGraphToolName.GET_EDGE_COUNT,
    description="Get the count of edges in a TigerGraph graph.",
    inputSchema=GetEdgeCountToolInput.model_json_schema(),
)

get_node_degree_tool = Tool(
    name=TigerGraphToolName.GET_NODE_DEGREE,
    description="Get the degree (number of connected edges) of a node in a TigerGraph graph.",
    inputSchema=GetNodeDegreeToolInput.model_json_schema(),
)


async def get_vertex_count(
    profile: Optional[str] = None,
    vertex_type: Optional[str] = None,
    realtime: bool = False,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Get vertex count."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)

        if vertex_type and vertex_type != "*":
            count = await conn.getVertexCount(vertex_type, realtime=realtime)
            
            return format_success(
                operation="get_vertex_count",
                summary=f"Success: Vertex count for type '{vertex_type}': {count:,}",
                data={
                    "vertex_type": vertex_type,
                    "count": count
                },
                suggestions=[
                    f"View vertices: get_nodes(vertex_type='{vertex_type}', limit=10)",
                    "Get all counts: get_vertex_count() (without vertex_type)"
                ],
                metadata={"graph_name": conn.graphname}
            )
        else:
            vertex_types = await conn.getVertexTypes()
            counts = {}
            for vtype in vertex_types:
                counts[vtype] = await conn.getVertexCount(vtype, realtime=realtime)
            total = sum(counts.values())
            
            return format_success(
                operation="get_vertex_count",
                summary=f"Success: Total vertices: {total:,} across {len(vertex_types)} types",
                data={
                    "counts_by_type": counts,
                    "total": total,
                    "type_count": len(vertex_types)
                },
                suggestions=[
                    "View specific type: get_vertex_count(vertex_type='<type>')",
                    "View schema: show_graph_details()"
                ],
                metadata={"graph_name": conn.graphname}
            )
    except TigerGraphException as e:
        error_msg = e.message if hasattr(e, 'message') else str(e)
        error_code = f" (Code: {e.code})" if hasattr(e, 'code') and e.code else ""
        return format_error(
            operation="get_vertex_count",
            error=Exception(f"{error_msg}{error_code}"),
            context={
                "vertex_type": vertex_type,
                "graph_name": graph_name or "default"
            }
        )
    except Exception as e:
        return format_error(
            operation="get_vertex_count",
            error=e,
            context={
                "vertex_type": vertex_type,
                "graph_name": graph_name or "default"
            }
        )


async def get_edge_count(
    profile: Optional[str] = None,
    edge_type: Optional[str] = None,
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Get edge count."""
    try:
        conn = get_connection(profile=profile, graph_name=graph_name)

        if edge_type and edge_type != "*":
            count = await conn.getEdgeCount(edge_type)
            
            return format_success(
                operation="get_edge_count",
                summary=f"Edge count for type '{edge_type}': {count:,}",
                data={"edge_type": edge_type, "count": count},
                suggestions=[
                    f"View edges: get_edges(edge_type='{edge_type}', limit=10)",
                    "Get all counts: get_edge_count() (without edge_type)"
                ],
                metadata={"graph_name": conn.graphname}
            )
        else:
            edge_types = await conn.getEdgeTypes()
            counts = {}
            for etype in edge_types:
                counts[etype] = await conn.getEdgeCount(etype)
            total = sum(counts.values())
            
            return format_success(
                operation="get_edge_count",
                summary=f"Total edges: {total:,} across {len(edge_types)} types",
                data={
                    "counts_by_type": counts,
                    "total": total,
                    "type_count": len(edge_types)
                },
                suggestions=[
                    "View specific type: get_edge_count(edge_type='<type>')",
                    "View schema: show_graph_details()"
                ],
                metadata={"graph_name": conn.graphname}
            )
    except TigerGraphException as e:
        error_msg = e.message if hasattr(e, 'message') else str(e)
        error_code = f" (Code: {e.code})" if hasattr(e, 'code') and e.code else ""
        return format_error(
            operation="get_edge_count",
            error=Exception(f"{error_msg}{error_code}"),
            context={
                "edge_type": edge_type,
                "graph_name": graph_name or "default"
            }
        )
    except Exception as e:
        return format_error(
            operation="get_edge_count",
            error=e,
            context={
                "edge_type": edge_type,
                "graph_name": graph_name or "default"
            }
        )


async def get_node_degree(
    profile: Optional[str] = None,
    vertex_type: str = None,
    vertex_id: str = None,
    edge_type: Optional[str] = None,
    direction: Optional[str] = "both",
    graph_name: Optional[str] = None,
) -> List[TextContent]:
    """Get the degree (number of connected edges) of a node."""
    try:
        # The schema used to allow null here, so keep treating it as the default.
        if direction is None:
            direction = "both"
        # Checked here as well as in the schema: not every client validates
        # arguments, and an unknown value would otherwise run the "both" query.
        if direction not in ("outgoing", "incoming", "both"):
            raise ValueError(
                f"Invalid direction '{direction}': must be 'outgoing', 'incoming', or 'both'."
            )

        conn = get_connection(profile=profile, graph_name=graph_name)

        # Values go in as escaped literals and type names are validated, so
        # caller input can never change the shape of the generated query.
        seed_vertex = f'to_vertex({gsql_string(vertex_id)}, "{gsql_identifier(vertex_type, "vertex_type")}")'

        # Build edge type parameter for v.outdegree()
        # If edge_type contains multiple types separated by |, convert to SET format
        if edge_type:
            edge_types = gsql_identifier_list(edge_type, "edge_type")
            if len(edge_types) > 1:
                # Multiple edge types: convert to SET<STRING> format
                edge_param = f"[{', '.join(gsql_string(et) for et in edge_types)}]"
            else:
                # Single edge type: use STRING format
                edge_param = gsql_string(edge_types[0])
            edge_filter = f"(({'|'.join(edge_types)}):e)"
        else:
            edge_param = ''
            edge_filter = "(ANY:e)"
        
        # Build query based on direction
        if direction == "outgoing":
            query = f"""
            INTERPRET QUERY () FOR GRAPH {conn.graphname} {{
                MaxAccum<INT> @@outgoing;
                SetAccum<VERTEX> @@seeds;
                
                @@seeds += {seed_vertex};
                seed = {{@@seeds}};
                
                result = SELECT s FROM seed:s
                         POST-ACCUM @@outgoing += s.outdegree({edge_param});
                
                PRINT @@outgoing AS outgoing;
            }}
            """
        elif direction == "incoming":
            # For incoming, traverse from all vertices to our target
            query = f"""
            INTERPRET QUERY () FOR GRAPH {conn.graphname} {{
                SumAccum<INT> @@incoming;
                SetAccum<VERTEX> @@seeds;
                
                @@seeds += {seed_vertex};
                seed = {{@@seeds}};
                
                result = SELECT s FROM ANY:s -{edge_filter}- seed:t
                         ACCUM @@incoming += 1;
                PRINT @@incoming AS incoming;
            }}
            """
        else:  # direction == "both"
            query = f"""
            INTERPRET QUERY () FOR GRAPH {conn.graphname} {{
                MaxAccum<INT> @@outgoing;
                SumAccum<INT> @@incoming;
                SetAccum<VERTEX> @@seeds;
                
                @@seeds += {seed_vertex};
                seed = {{@@seeds}};
                
                // Get outgoing degree using vertex function
                result1 = SELECT s FROM seed:s
                          POST-ACCUM @@outgoing += s.outdegree({edge_param});
                
                // Count incoming edges by traversing
                result2 = SELECT s FROM ANY:s -{edge_filter}- seed:t
                          ACCUM @@incoming += 1;
                
                PRINT @@outgoing AS outgoing, @@incoming AS incoming;
            }}
            """
        
        result = await conn.runInterpretedQuery(query)
        
        # Parse results based on direction
        outgoing_count = 0
        incoming_count = 0
        
        if result and len(result) > 0:
            if direction == "outgoing":
                outgoing_count = result[0].get("outgoing", 0)
            elif direction == "incoming":
                incoming_count = result[0].get("incoming", 0)
            else:  # both
                outgoing_count = result[0].get("outgoing", 0)
                incoming_count = result[0].get("incoming", 0)

        result_data = {
            "outgoing_degree": outgoing_count if direction in ["outgoing", "both"] else None,
            "incoming_degree": incoming_count if direction in ["incoming", "both"] else None,
            "total_degree": outgoing_count + incoming_count if direction == "both" else (outgoing_count if direction == "outgoing" else incoming_count),
        }
        
        return format_success(
            operation="get_node_degree",
            summary=f"Degree for node '{vertex_id}': {result_data['total_degree']} edges ({direction})",
            data=result_data,
            suggestions=[
                f"View edges: get_node_edges(vertex_type='{vertex_type}', vertex_id='{vertex_id}')",
                f"View neighbors: get_neighbors(vertex_type='{vertex_type}', vertex_id='{vertex_id}')",
                f"View node: get_node(vertex_type='{vertex_type}', vertex_id='{vertex_id}')"
            ],
            metadata={"graph_name": conn.graphname}
        )
    except TigerGraphException as e:
        error_msg = e.message if hasattr(e, 'message') else str(e)
        error_code = f" (Code: {e.code})" if hasattr(e, 'code') and e.code else ""
        return format_error(
            operation="get_node_degree",
            error=Exception(f"{error_msg}{error_code}"),
            context={
                "vertex_type": vertex_type,
                "vertex_id": vertex_id,
                "direction": direction,
                "graph_name": graph_name or "default"
            }
        )
    except Exception as e:
        return format_error(
            operation="get_node_degree",
            error=e,
            context={
                "vertex_type": vertex_type,
                "vertex_id": vertex_id,
                "direction": direction,
                "graph_name": graph_name or "default"
            }
        )



async def get_server_info(profile: Optional[str] = None) -> List[TextContent]:
    """Reachability and version of the server.

    A version report proves the server is up, so the health check is only
    used when the version request fails: it tells a server that is down from
    one that is up but did not report a version.
    """
    try:
        conn = get_connection(profile=profile)
    except Exception as e:
        return format_error(operation="get_server_info", error=e, context={"profile": profile})

    data: dict = {"host": conn.host}
    try:
        try:
            components = await conn.getVersion()
        except (IndexError, ValueError):
            # pyTigerGraph reads the report by line position; if the layout
            # differs, fall back to the raw text and find the product line.
            raw = await conn.getVersion(raw=True)
            data["version_report"] = raw
            product = next(
                (line for line in str(raw).splitlines() if line.strip().startswith("product")), "")
        else:
            data["components"] = components
            product = next(
                (c.get("version", "") for c in components or [] if c.get("name") == "product"), "")
    except Exception as version_error:
        try:
            await conn.ping()
        except Exception as ping_error:
            return format_error(
                operation="get_server_info",
                error=Exception(f"Server not reachable: {ping_error}"),
                context={"host": conn.host},
            )
        data["reachable"] = True
        data["unavailable"] = [f"version: {version_error}"]
        return format_success(
            operation="get_server_info",
            summary=f"TigerGraph at {conn.host} is reachable; its version could not be read",
            data=data,
            suggestions=["Check the credentials: the version report needs an authenticated request"],
        )

    data["reachable"] = True
    match = _VERSION_RE.search(product or "")
    if match:
        data["version"] = match.group(0)
    version = data.get("version")
    return format_success(
        operation="get_server_info",
        summary=(
            f"TigerGraph {version} at {conn.host}" if version
            else f"TigerGraph at {conn.host} is reachable; its version was not in the report"
        ),
        data=data,
    )
