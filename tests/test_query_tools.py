"""Tests for tigergraph_mcp.tools.query_tools."""

import unittest
from unittest.mock import patch

from tests.mcp import MCPToolTestBase
from tigergraph_mcp.tools.query_tools import (
    drop_query,
    get_neighbors,
    install_query,
    is_query_installed,
    run_installed_query,
    run_query,
    show_query,
    get_query_metadata,
    update_query_description,
    get_query_description,
)

PATCH_TARGET = "tigergraph_mcp.tools.query_tools.get_connection"


class TestRunQuery(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_gsql_query(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"v": []}]

        query = "INTERPRET QUERY () FOR GRAPH G { SELECT v FROM Person:v; PRINT v; }"
        result = await run_query(query_text=query)
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["query_type"], "GSQL")

    @patch(PATCH_TARGET)
    async def test_cypher_query_detected(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"n": []}]

        query = "INTERPRET OPENCYPHER QUERY () FOR GRAPH G { MATCH (n) RETURN n LIMIT 5 }"
        result = await run_query(query_text=query)
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["query_type"], "openCypher")

    @patch(PATCH_TARGET)
    async def test_params_forwarded_with_types(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"R": []}]

        query = "INTERPRET QUERY (INT top_k, STRING name) FOR GRAPH G { PRINT top_k; }"
        params = {"top_k": 5, "name": "alice"}
        result = await run_query(query_text=query, params=params)
        resp = self.assert_success(result)
        self.mock_conn.runInterpretedQuery.assert_called_once_with(query, params)
        self.assertEqual(resp["data"]["parameters"], params)

    @patch(PATCH_TARGET)
    async def test_no_params_sends_none(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{}]

        query = "INTERPRET QUERY () FOR GRAPH G { PRINT 1; }"
        for params in (None, {}):
            self.mock_conn.runInterpretedQuery.reset_mock()
            await run_query(query_text=query, params=params)
            self.mock_conn.runInterpretedQuery.assert_called_once_with(query, None)

    @patch(PATCH_TARGET)
    async def test_exception(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.side_effect = Exception("syntax error")

        result = await run_query(query_text="bad query")
        self.assert_error(result)


class TestRunInstalledQuery(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInstalledQuery.return_value = [{"result": 42}]

        result = await run_installed_query(
            query_name="myQuery", params={"p": "value"}
        )
        resp = self.assert_success(result)
        self.assertIn("myQuery", resp["summary"])
        self.mock_conn.runInstalledQuery.assert_called_once_with(
            "myQuery", {"p": "value"}
        )

    @patch(PATCH_TARGET)
    async def test_no_params(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInstalledQuery.return_value = [{}]

        result = await run_installed_query(query_name="simple")
        self.assert_success(result)
        self.mock_conn.runInstalledQuery.assert_called_once_with("simple", {})

    @patch(PATCH_TARGET)
    async def test_limits_forwarded(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInstalledQuery.return_value = [{}]

        result = await run_installed_query(
            query_name="slow",
            params={"k": 1},
            timeout_ms=600000,
            size_limit_bytes="1048576",
            thread_limit=4,
            memory_limit_mb=2048,
            replica=2,
        )
        self.assert_success(result)
        self.mock_conn.runInstalledQuery.assert_called_once_with(
            "slow", {"k": 1},
            timeout=600000, sizeLimit=1048576, threadLimit=4,
            memoryLimit=2048, replica=2,
        )

    @patch(PATCH_TARGET)
    async def test_invalid_limit_rejected_before_running(self, mock_gc):
        mock_gc.return_value = self.mock_conn

        for bad in (0, -5, "abc", True, 1.5):
            result = await run_installed_query(query_name="q", timeout_ms=bad)
            self.assert_error(result)
        self.mock_conn.runInstalledQuery.assert_not_called()

    @patch(PATCH_TARGET)
    async def test_exception(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInstalledQuery.side_effect = Exception("query not found")

        result = await run_installed_query(query_name="missing")
        self.assert_error(result)


class TestInstallQuery(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.gsql.return_value = "Successfully created query myQuery"

        query_text = "CREATE QUERY myQuery() FOR GRAPH G { PRINT 1; }"
        result = await install_query(query_text=query_text)
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["query_name"], "myQuery")

    @patch(PATCH_TARGET)
    async def test_gsql_error(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.gsql.return_value = 'Encountered "SELECT" — Syntax Error'

        result = await install_query(query_text="CREATE QUERY bad() { bad }")
        self.assert_error(result)

    @patch(PATCH_TARGET)
    async def test_query_name_extraction(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.gsql.return_value = "OK"

        result = await install_query(
            query_text="CREATE QUERY getFriends(VERTEX<Person> p) FOR GRAPH G { }"
        )
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["query_name"], "getFriends")

    @patch(PATCH_TARGET)
    async def test_query_name_in_any_case_or_spacing(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.gsql.return_value = "Successfully created query q1"

        for text in (
            "create query q1() for graph G { PRINT 1; }",
            "CREATE  QUERY q1() FOR GRAPH G { PRINT 1; }",
            "CREATE QUERY\nq1() FOR GRAPH G { PRINT 1; }",
            "CREATE OR REPLACE QUERY q1() FOR GRAPH G { PRINT 1; }",
            "create or replace distributed query q1() for graph G { PRINT 1; }",
        ):
            with self.subTest(text=text):
                resp = self.assert_success(await install_query(query_text=text))
                self.assertEqual(resp["data"]["query_name"], "q1")

    @patch(PATCH_TARGET)
    async def test_unparseable_name_does_not_fail_a_created_query(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.gsql.return_value = "OK"

        resp = self.assert_success(await install_query(query_text="INSTALL QUERY ALL"))
        self.assertIsNone(resp["data"]["query_name"])
        self.mock_conn.gsql.assert_awaited_once()


class TestDropQuery(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.dropQueries.return_value = {"error": False, "message": "Successfully dropped query q1"}

        result = await drop_query(query_name="q1")
        self.assert_success(result)

    @patch(PATCH_TARGET)
    async def test_gsql_error(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.dropQueries.side_effect = Exception("Query 'q1' does not exist")

        result = await drop_query(query_name="q1")
        self.assert_error(result)


class TestShowQuery(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.showQuery.return_value = "CREATE QUERY myQ() { PRINT 1; }"

        result = await show_query(query_name="myQ")
        resp = self.assert_success(result)
        self.assertIn("myQ", resp["data"]["query_name"])

    @patch(PATCH_TARGET)
    async def test_exception(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.showQuery.side_effect = Exception("query not found")

        result = await show_query(query_name="nope")
        self.assert_error(result)


class TestGetQueryMetadata(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryMetadata.return_value = {"params": [], "return": "JSON"}

        result = await get_query_metadata(query_name="myQ")
        self.assert_success(result)

    @patch(PATCH_TARGET)
    async def test_exception(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryMetadata.side_effect = Exception("not found")

        result = await get_query_metadata(query_name="nope")
        self.assert_error(result)


class TestUpdateQueryDescription(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.updateQueryDescription.return_value = {"error": False}

        result = await update_query_description(
            query_name="myQ",
            query_description="Returns friends.",
            parameter_descriptions={"personId": "ID of the person"},
        )
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["query_name"], "myQ")
        self.mock_conn.updateQueryDescription.assert_called_once_with(
            "myQ", "Returns friends.", {"personId": "ID of the person"}
        )

    @patch(PATCH_TARGET)
    async def test_no_param_descriptions(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.updateQueryDescription.return_value = {"error": False}

        result = await update_query_description(
            query_name="myQ", query_description="Returns friends."
        )
        self.assert_success(result)
        self.mock_conn.updateQueryDescription.assert_called_once_with(
            "myQ", "Returns friends.", {}
        )

    @patch(PATCH_TARGET)
    async def test_exception(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.updateQueryDescription.side_effect = Exception("unsupported version")

        result = await update_query_description(
            query_name="myQ", query_description="x"
        )
        self.assert_error(result)


class TestGetQueryDescription(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryDescription.return_value = [
            {"queryName": "myQ", "description": "Returns friends."}
        ]

        result = await get_query_description(query_name="myQ")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["query_name"], "myQ")

    @patch(PATCH_TARGET)
    async def test_default_all(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryDescription.return_value = []

        result = await get_query_description()
        self.assert_success(result)
        self.mock_conn.getQueryDescription.assert_called_once_with("all")

    @patch(PATCH_TARGET)
    async def test_exception(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryDescription.side_effect = Exception("not found")

        result = await get_query_description(query_name="nope")
        self.assert_error(result)


class TestIsQueryInstalled(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_installed(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryMetadata.return_value = {"params": []}

        result = await is_query_installed(query_name="myQ")
        resp = self.assert_success(result)
        self.assertTrue(resp["data"]["installed"])

    @patch(PATCH_TARGET)
    async def test_not_installed(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryMetadata.side_effect = Exception("not found")

        result = await is_query_installed(query_name="nope")
        resp = self.assert_success(result)
        self.assertFalse(resp["data"]["installed"])


class TestGetNeighbors(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [
            {"neighbors": [{"v_id": "u2"}, {"v_id": "u3"}]}
        ]

        result = await get_neighbors(vertex_type="Person", vertex_id="u1")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["count"], 2)

    @patch(PATCH_TARGET)
    async def test_with_edge_type_filter(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [
            {"neighbors": [{"v_id": "u2"}]}
        ]

        result = await get_neighbors(
            vertex_type="Person", vertex_id="u1", edge_type="FOLLOWS"
        )
        resp = self.assert_success(result)
        query_arg = self.mock_conn.runInterpretedQuery.call_args[0][0]
        self.assertIn("FOLLOWS", query_arg)

    @patch(PATCH_TARGET)
    async def test_with_target_type(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"neighbors": []}]

        result = await get_neighbors(
            vertex_type="Person",
            vertex_id="u1",
            target_vertex_type="Product",
        )
        query_arg = self.mock_conn.runInterpretedQuery.call_args[0][0]
        self.assertIn("Product", query_arg)

    @patch(PATCH_TARGET)
    async def test_empty_result(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"neighbors": []}]

        result = await get_neighbors(vertex_type="Person", vertex_id="u1")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["count"], 0)

    @patch(PATCH_TARGET)
    async def test_vertex_id_is_escaped(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"neighbors": []}]

        await get_neighbors(vertex_type="Person", vertex_id='a"b\\c')
        query_arg = self.mock_conn.runInterpretedQuery.call_args[0][0]
        self.assertIn('to_vertex("a\\"b\\\\c", "Person")', query_arg)

    @patch(PATCH_TARGET)
    async def test_multiple_edge_types(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"neighbors": []}]

        await get_neighbors(vertex_type="Person", vertex_id="u1", edge_type="FOLLOWS | LIKES")
        query_arg = self.mock_conn.runInterpretedQuery.call_args[0][0]
        self.assertIn("((FOLLOWS|LIKES):e)", query_arg)

    @patch(PATCH_TARGET)
    async def test_invalid_input_rejected_before_running(self, mock_gc):
        mock_gc.return_value = self.mock_conn

        for kwargs in (
            {"vertex_type": 'Person", "x'},
            {"vertex_type": "Person", "edge_type": "FOLLOWS):e) - ANY:t; //"},
            {"vertex_type": "Person", "target_vertex_type": "Product:t"},
            {"vertex_type": "Person", "limit": "5; PRINT 1"},
        ):
            result = await get_neighbors(vertex_id="u1", **kwargs)
            self.assert_error(result)
        self.mock_conn.runInterpretedQuery.assert_not_called()


class TestProfilePropagation(MCPToolTestBase):
    """Verify profile is forwarded to get_connection for query tools."""

    @patch(PATCH_TARGET)
    async def test_run_query_with_profile(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInterpretedQuery.return_value = [{"v": []}]

        result = await run_query(
            query_text="INTERPRET QUERY () FOR GRAPH G { PRINT 1; }",
            profile="staging",
        )
        self.assert_success(result)
        mock_gc.assert_called_with(profile="staging", graph_name=None)

    @patch(PATCH_TARGET)
    async def test_run_installed_query_with_profile(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInstalledQuery.return_value = [{"result": "ok"}]

        result = await run_installed_query(
            query_name="myQuery",
            profile="analytics",
            graph_name="FinGraph",
        )
        self.assert_success(result)
        mock_gc.assert_called_with(profile="analytics", graph_name="FinGraph")

    @patch(PATCH_TARGET)
    async def test_install_query_with_profile(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.gsql.return_value = "Successfully created query"

        result = await install_query(
            query_text="CREATE QUERY foo() { PRINT 1; }",
            profile="prod",
        )
        mock_gc.assert_called_with(profile="prod", graph_name=None)


if __name__ == "__main__":
    unittest.main()
