"""Tests for tigergraph_mcp.tools.statistics_tools."""

import unittest
from unittest.mock import patch

from tests.mcp import MCPToolTestBase
from tigergraph_mcp.tools.statistics_tools import (
    get_server_info,
    get_edge_count,
    get_node_degree,
    get_vertex_count,
    GetNodeDegreeToolInput,
)

PATCH_TARGET = "tigergraph_mcp.tools.statistics_tools.get_connection"


class TestGetVertexCount(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_single_type(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVertexCount.return_value = 42

        result = await get_vertex_count(vertex_type="Person")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["count"], 42)
        self.assertEqual(resp["data"]["vertex_type"], "Person")

    @patch(PATCH_TARGET)
    async def test_all_types(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVertexTypes.return_value = ["Person", "Product"]
        self.mock_conn.getVertexCount.side_effect = [100, 50]

        result = await get_vertex_count()
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["total"], 150)
        self.assertEqual(resp["data"]["counts_by_type"]["Person"], 100)
        self.assertEqual(resp["data"]["counts_by_type"]["Product"], 50)

    @patch(PATCH_TARGET)
    async def test_exception(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVertexCount.side_effect = Exception("not found")

        result = await get_vertex_count(vertex_type="Bad")
        self.assert_error(result)


class TestGetEdgeCount(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_single_type(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getEdgeCount.return_value = 200

        result = await get_edge_count(edge_type="FOLLOWS")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["count"], 200)

    @patch(PATCH_TARGET)
    async def test_all_types(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getEdgeTypes.return_value = ["FOLLOWS", "PURCHASED"]
        self.mock_conn.getEdgeCount.side_effect = [200, 80]

        result = await get_edge_count()
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["total"], 280)


class TestGetNodeDegree(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_outgoing(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"outgoing": 5}]

        result = await get_node_degree(
            vertex_type="Person", vertex_id="u1", direction="outgoing"
        )
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["outgoing_degree"], 5)
        self.assertEqual(resp["data"]["total_degree"], 5)

    @patch(PATCH_TARGET)
    async def test_incoming(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"incoming": 3}]

        result = await get_node_degree(
            vertex_type="Person", vertex_id="u1", direction="incoming"
        )
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["incoming_degree"], 3)

    @patch(PATCH_TARGET)
    async def test_both(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [
            {"outgoing": 5, "incoming": 3}
        ]

        result = await get_node_degree(
            vertex_type="Person", vertex_id="u1", direction="both"
        )
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["total_degree"], 8)

    @patch(PATCH_TARGET)
    async def test_with_edge_type(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"outgoing": 2}]

        result = await get_node_degree(
            vertex_type="Person",
            vertex_id="u1",
            edge_type="FOLLOWS",
            direction="outgoing",
        )
        query_arg = self.mock_conn.runInterpretedQuery.call_args[0][0]
        self.assertIn("FOLLOWS", query_arg)

    @patch(PATCH_TARGET)
    async def test_vertex_id_is_escaped(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"outgoing": 0, "incoming": 0}]

        await get_node_degree(vertex_type="Person", vertex_id='x"); PRINT 1; //')
        query_arg = self.mock_conn.runInterpretedQuery.call_args[0][0]
        self.assertIn('to_vertex("x\\"); PRINT 1; //", "Person")', query_arg)

    @patch(PATCH_TARGET)
    async def test_multiple_edge_types(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"outgoing": 0, "incoming": 0}]

        await get_node_degree(vertex_type="Person", vertex_id="u1", edge_type="FOLLOWS|LIKES")
        query_arg = self.mock_conn.runInterpretedQuery.call_args[0][0]
        self.assertIn('outdegree(["FOLLOWS", "LIKES"])', query_arg)
        self.assertIn("((FOLLOWS|LIKES):e)", query_arg)

    @patch(PATCH_TARGET)
    async def test_invalid_type_rejected_before_running(self, mock_gc):
        mock_gc.return_value = self.mock_conn

        for kwargs in ({"vertex_type": 'Person")'}, {"vertex_type": "Person", "edge_type": 'A", "B'}):
            result = await get_node_degree(vertex_id="u1", **kwargs)
            self.assert_error(result)
        self.mock_conn.runInterpretedQuery.assert_not_called()

    @patch(PATCH_TARGET)
    async def test_unknown_direction_rejected_before_running(self, mock_gc):
        mock_gc.return_value = self.mock_conn

        for direction in ("out", "OUTGOING", ""):
            with self.subTest(direction=direction):
                result = await get_node_degree(
                    vertex_type="Person", vertex_id="u1", direction=direction
                )
                resp = self.assert_error(result)
                self.assertIn("'outgoing', 'incoming', or 'both'", resp["error"])
        self.mock_conn.runInterpretedQuery.assert_not_called()

    @patch(PATCH_TARGET)
    async def test_none_direction_counts_both(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [
            {"outgoing": 5, "incoming": 3}
        ]

        result = await get_node_degree(
            vertex_type="Person", vertex_id="u1", direction=None
        )
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["total_degree"], 8)

    def test_schema_lists_directions(self):
        prop = GetNodeDegreeToolInput.model_json_schema()["properties"]["direction"]
        self.assertEqual(prop["enum"], ["outgoing", "incoming", "both"])
        self.assertEqual(prop["default"], "both")


class TestProfilePropagation(MCPToolTestBase):
    """Verify profile is forwarded to get_connection for statistics tools."""

    @patch(PATCH_TARGET)
    async def test_get_vertex_count_with_profile(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVertexCount.return_value = 10

        result = await get_vertex_count(vertex_type="Person", profile="staging")
        self.assert_success(result)
        mock_gc.assert_called_with(profile="staging", graph_name=None)

    @patch(PATCH_TARGET)
    async def test_get_edge_count_with_profile(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getEdgeCount.return_value = 50

        result = await get_edge_count(edge_type="FOLLOWS", profile="analytics")
        self.assert_success(result)
        mock_gc.assert_called_with(profile="analytics", graph_name=None)


class TestRealtimeCount(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_realtime_passed_through(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVertexCount.return_value = 5

        self.assert_success(await get_vertex_count(vertex_type="Person", realtime=True))
        self.mock_conn.getVertexCount.assert_awaited_once_with("Person", realtime=True)


VERSION_COMPONENTS = [
    {"name": "product", "version": "release_4.2.1_10-14-2025", "hash": "abc", "datetime": "x"},
    {"name": "gpe", "version": "release_4.2.1_10-14-2025", "hash": "def", "datetime": "x"},
]


class TestServerInfo(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_version_without_health_check(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVersion.return_value = VERSION_COMPONENTS

        resp = self.assert_success(await get_server_info())
        self.assertTrue(resp["data"]["reachable"])
        self.assertEqual(resp["data"]["version"], "4.2.1")
        self.assertIn("4.2.1", resp["summary"])
        self.mock_conn.ping.assert_not_called()

    @patch(PATCH_TARGET)
    async def test_unexpected_version_layout_falls_back_to_raw(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        raw = "TigerGraph RESTPP:\n--- Version ---\nproduct release_4.3.0_01-02-2026 hash\n"
        self.mock_conn.getVersion.side_effect = [IndexError("list index out of range"), raw]

        resp = self.assert_success(await get_server_info())
        self.assertEqual(resp["data"]["version"], "4.3.0")
        self.assertEqual(resp["data"]["version_report"], raw)
        self.mock_conn.ping.assert_not_called()

    @patch(PATCH_TARGET)
    async def test_version_fails_but_server_answers(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVersion.side_effect = Exception("401 Unauthorized")
        self.mock_conn.ping.return_value = {"error": False, "message": "pong"}

        resp = self.assert_success(await get_server_info())
        self.assertTrue(resp["data"]["reachable"])
        self.assertNotIn("version", resp["data"])
        self.assertIn("401", resp["data"]["unavailable"][0])

    @patch(PATCH_TARGET)
    async def test_unreachable(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVersion.side_effect = Exception("connection refused")
        self.mock_conn.ping.side_effect = Exception("connection refused")

        resp = self.assert_error(await get_server_info())
        self.assertIn("not reachable", resp["error"])

if __name__ == "__main__":
    unittest.main()
