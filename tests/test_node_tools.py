"""Tests for tigergraph_mcp.tools.node_tools."""

import unittest
from unittest.mock import patch

from pyTigerGraph.common.exception import TigerGraphException

from tests.mcp import MCPToolTestBase
from tigergraph_mcp.tools.node_tools import (
    add_node,
    add_nodes,
    delete_node,
    delete_nodes,
    get_node,
    get_nodes,
    get_node_edges,
    has_node,
)

PATCH_TARGET = "tigergraph_mcp.tools.node_tools.get_connection"


class TestAddNode(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.upsertVertex.return_value = None

        result = await add_node(
            vertex_type="Person",
            vertex_id="user1",
            attributes={"name": "Alice", "age": 30},
        )
        resp = self.assert_success(result)
        self.assertIn("user1", resp["summary"])
        self.mock_conn.upsertVertex.assert_called_once_with(
            "Person", "user1", {"name": "Alice", "age": 30}
        )

    @patch(PATCH_TARGET)
    async def test_exception(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.upsertVertex.side_effect = Exception("vertex type not found")

        result = await add_node(vertex_type="Bad", vertex_id="x")
        self.assert_error(result)

    @patch(PATCH_TARGET)
    async def test_no_attributes(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.upsertVertex.return_value = None

        result = await add_node(vertex_type="Person", vertex_id="user2")
        self.assert_success(result)
        self.mock_conn.upsertVertex.assert_called_once_with("Person", "user2", {})


class TestAddNodes(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.upsertVertices.return_value = None

        vertices = [
            {"id": "u1", "name": "Alice"},
            {"id": "u2", "name": "Bob"},
        ]
        result = await add_nodes(vertex_type="Person", vertices=vertices)
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["success_count"], 2)
        self.assertEqual(resp["data"]["failed_count"], 0)

    @patch(PATCH_TARGET)
    async def test_missing_primary_key(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.upsertVertices.return_value = None

        vertices = [
            {"id": "u1", "name": "Alice"},
            {"name": "Bob"},  # missing "id"
        ]
        result = await add_nodes(vertex_type="Person", vertices=vertices)
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["success_count"], 1)
        self.assertEqual(resp["data"]["failed_count"], 1)

    @patch(PATCH_TARGET)
    async def test_custom_vertex_id_field(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.upsertVertices.return_value = None

        vertices = [{"ACCT_ID": 1001, "balance": 100.0}]
        result = await add_nodes(
            vertex_type="Account", vertices=vertices, vertex_id="ACCT_ID"
        )
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["success_count"], 1)


class TestGetNode(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_found(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVerticesById.return_value = [
            {"v_id": "user1", "v_type": "Person", "attributes": {"name": "Alice"}}
        ]

        result = await get_node(vertex_type="Person", vertex_id="user1")
        resp = self.assert_success(result)
        self.assertIn("user1", resp["summary"])

    @patch(PATCH_TARGET)
    async def test_not_found(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVerticesById.return_value = []

        result = await get_node(vertex_type="Person", vertex_id="missing")
        resp = self.assert_success(result)
        self.assertIn("not found", resp["summary"])


class TestGetNodes(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_with_filter(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVertices.return_value = [
            {"v_id": "u1", "attributes": {"age": 30}},
        ]

        result = await get_nodes(vertex_type="Person", where="age > 25", limit=10)
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["count"], 1)

    @patch(PATCH_TARGET)
    async def test_no_results(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVertices.return_value = []

        result = await get_nodes(vertex_type="Person")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["count"], 0)


class TestDeleteNode(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_deleted(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.delVerticesById.return_value = 1

        result = await delete_node(vertex_type="Person", vertex_id="u1")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["deleted_count"], 1)

    @patch(PATCH_TARGET)
    async def test_not_found(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.delVerticesById.return_value = 0

        result = await delete_node(vertex_type="Person", vertex_id="nope")
        resp = self.assert_success(result)
        self.assertIn("No vertex", resp["summary"])


class TestDeleteNodes(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_by_ids(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.delVerticesById.return_value = 3

        result = await delete_nodes(
            vertex_type="Person", vertex_ids=["u1", "u2", "u3"]
        )
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["deleted_count"], 3)

    @patch(PATCH_TARGET)
    async def test_by_where(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.delVertices.return_value = 5

        result = await delete_nodes(vertex_type="Person", where="age > 70")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["deleted_count"], 5)


class TestHasNode(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_exists(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVerticesById.return_value = [{"v_id": "u1"}]

        result = await has_node(vertex_type="Person", vertex_id="u1")
        resp = self.assert_success(result)
        self.assertIs(resp["data"]["exists"], True)

    @patch(PATCH_TARGET)
    async def test_not_exists(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVerticesById.return_value = []

        result = await has_node(vertex_type="Person", vertex_id="nope")
        resp = self.assert_success(result)
        self.assertIs(resp["data"]["exists"], False)

    @patch(PATCH_TARGET)
    async def test_integer_id_zero(self, mock_gc):
        # pyTigerGraph refuses a falsy ID with "No vertex ID was specified.",
        # which used to turn has_node(vertex_id=0) into a failure.
        mock_gc.return_value = self.mock_conn

        async def get_vertices_by_id(vertex_type, vertex_ids):
            if not vertex_ids:
                raise TigerGraphException("No vertex ID was specified.", None)
            return [{"v_id": str(vertex_ids)}]

        self.mock_conn.getVerticesById.side_effect = get_vertices_by_id

        result = await has_node(vertex_type="Person", vertex_id=0)
        resp = self.assert_success(result)
        self.assertIs(resp["data"]["exists"], True)
        self.mock_conn.getVerticesById.assert_awaited_once_with("Person", "0")

    @patch(PATCH_TARGET)
    async def test_missing_id_rejected(self, mock_gc):
        mock_gc.return_value = self.mock_conn

        for vertex_id in (None, ""):
            with self.subTest(vertex_id=vertex_id):
                result = await has_node(vertex_type="Person", vertex_id=vertex_id)
                resp = self.assert_error(result)
                self.assertIn("vertex_id is required", resp["error"])
        self.mock_conn.getVerticesById.assert_not_called()

    @patch(PATCH_TARGET)
    async def test_error_601_means_not_exists(self, mock_gc):
        # What TigerGraph actually returns for a vertex ID that isn't there.
        mock_gc.return_value = self.mock_conn

        for code in ("601", 601):
            with self.subTest(code=code):
                self.mock_conn.getVerticesById.side_effect = TigerGraphException(
                    "Input parameter 'nope' is not a valid vertex id for vertex type = Person.",
                    code,
                )
                result = await has_node(vertex_type="Person", vertex_id="nope")
                resp = self.assert_success(result)
                self.assertIs(resp["data"]["exists"], False)

    @patch(PATCH_TARGET)
    async def test_other_errors_still_fail(self, mock_gc):
        mock_gc.return_value = self.mock_conn

        for error in (
            TigerGraphException("Vertex type 'Persn' does not exist.", "REST-30000"),
            TigerGraphException("Unexpected response", None),
            ConnectionError("Connection refused"),
        ):
            with self.subTest(error=str(error)):
                self.mock_conn.getVerticesById.side_effect = error
                result = await has_node(vertex_type="Person", vertex_id="u1")
                resp = self.assert_error(result)
                self.assertNotIn("exists", resp.get("data") or {})


class TestGetNodeEdges(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getEdges.return_value = [
            {"e_type": "FOLLOWS", "from_id": "u1", "to_id": "u2"},
            {"e_type": "FOLLOWS", "from_id": "u1", "to_id": "u3"},
        ]

        result = await get_node_edges(vertex_type="Person", vertex_id="u1")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["count"], 2)

    @patch(PATCH_TARGET)
    async def test_no_edges(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getEdges.return_value = []

        result = await get_node_edges(vertex_type="Person", vertex_id="u1")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["count"], 0)

    @patch(PATCH_TARGET)
    async def test_with_edge_type_filter(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getEdges.return_value = [
            {"e_type": "FOLLOWS", "from_id": "u1", "to_id": "u2"},
        ]

        result = await get_node_edges(
            vertex_type="Person", vertex_id="u1", edge_type="FOLLOWS"
        )
        resp = self.assert_success(result)
        self.mock_conn.getEdges.assert_called_once_with(
            sourceVertexType="Person",
            sourceVertexId="u1",
            edgeType="FOLLOWS",
            limit=100,
        )

    @patch(PATCH_TARGET)
    async def test_limit_is_passed_to_tigergraph(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getEdges.return_value = [
            {"e_type": "FOLLOWS", "from_id": "u1", "to_id": "u2"},
            {"e_type": "FOLLOWS", "from_id": "u1", "to_id": "u3"},
        ]

        result = await get_node_edges(vertex_type="Person", vertex_id="u1", limit=2)
        resp = self.assert_success(result)
        self.assertEqual(self.mock_conn.getEdges.call_args.kwargs["limit"], 2)
        self.assertEqual(resp["data"]["count"], 2)
        self.assertTrue(resp["data"]["has_more"])

    @patch(PATCH_TARGET)
    async def test_numeric_string_limit_accepted(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getEdges.return_value = []

        result = await get_node_edges(vertex_type="Person", vertex_id="u1", limit="5")
        self.assert_success(result)
        self.assertEqual(self.mock_conn.getEdges.call_args.kwargs["limit"], 5)

    @patch(PATCH_TARGET)
    async def test_no_limit(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getEdges.return_value = [
            {"e_type": "FOLLOWS", "from_id": "u1", "to_id": f"u{i}"} for i in range(150)
        ]

        result = await get_node_edges(vertex_type="Person", vertex_id="u1", limit=None)
        resp = self.assert_success(result)
        self.assertIsNone(self.mock_conn.getEdges.call_args.kwargs["limit"])
        self.assertEqual(resp["data"]["count"], 150)

    @patch(PATCH_TARGET)
    async def test_invalid_limit_rejected_before_calling(self, mock_gc):
        # limit=-1 used to be sliced locally as edges[:-1], silently dropping
        # the last edge.
        mock_gc.return_value = self.mock_conn

        for limit in (-1, 0, True, "ten", 2.5):
            with self.subTest(limit=limit):
                result = await get_node_edges(
                    vertex_type="Person", vertex_id="u1", limit=limit
                )
                resp = self.assert_error(result)
                self.assertIn("positive integer", resp["error"])
        self.mock_conn.getEdges.assert_not_called()


class TestProfilePropagation(MCPToolTestBase):
    """Verify profile is forwarded to get_connection for node tools."""

    @patch(PATCH_TARGET)
    async def test_add_node_with_profile(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.upsertVertex.return_value = None

        result = await add_node(
            vertex_type="Person", vertex_id="u1", profile="staging"
        )
        self.assert_success(result)
        mock_gc.assert_called_with(profile="staging", graph_name=None)

    @patch(PATCH_TARGET)
    async def test_get_node_with_profile_and_graph(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getVerticesById.return_value = [{"v_id": "u1"}]

        result = await get_node(
            vertex_type="Person",
            vertex_id="u1",
            profile="analytics",
            graph_name="FinGraph",
        )
        self.assert_success(result)
        mock_gc.assert_called_with(profile="analytics", graph_name="FinGraph")

    @patch(PATCH_TARGET)
    async def test_delete_node_none_profile(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.delVerticesById.return_value = 1

        result = await delete_node(vertex_type="Person", vertex_id="u1")
        self.assert_success(result)
        mock_gc.assert_called_with(profile=None, graph_name=None)


if __name__ == "__main__":
    unittest.main()
