"""Tests for tigergraph_mcp.tools.query_tools."""

import unittest
from unittest.mock import patch

from pyTigerGraph.common.exception import TigerGraphException

from tests.mcp import MCPToolTestBase
from tigergraph_mcp.tool_annotations import DESTRUCTIVE, READ_ONLY
from tigergraph_mcp.tools.query_tools import (
    abort_query,
    drop_query,
    get_running_queries,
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

    @patch(PATCH_TARGET)
    async def test_statement_runs_in_its_graph(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.graphname = "Default"
        self.mock_conn.gsql.return_value = "Successfully created queries: [q1]."

        cases = [
            # FOR GRAPH names the graph
            ("CREATE QUERY q1() FOR GRAPH Social { PRINT 1; }", "USE GRAPH Social\n"),
            ("create query q1() for graph Social { PRINT 1; }", "USE GRAPH Social\n"),
            # no FOR GRAPH: the connection's graph
            ("CREATE QUERY q1() { PRINT 1; }", "USE GRAPH Default\n"),
        ]
        for text, prefix in cases:
            with self.subTest(text=text):
                self.mock_conn.gsql.reset_mock()
                self.assert_success(await install_query(query_text=text))
                self.assertEqual(self.mock_conn.gsql.await_args.args[0], prefix + text)

    @patch(PATCH_TARGET)
    async def test_text_that_selects_a_graph_is_sent_unchanged(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.gsql.return_value = "Successfully created queries: [q1]."

        text = "use graph Social\nCREATE QUERY q1() FOR GRAPH Social { PRINT 1; }"
        self.assert_success(await install_query(query_text=text))
        self.assertEqual(self.mock_conn.gsql.await_args.args[0], text)

    @patch(PATCH_TARGET)
    async def test_gsql_error_output_is_an_error(self, mock_gc):
        mock_gc.return_value = self.mock_conn

        for output in (
            "Error: Currently not using any graphs! Please use 'USE GRAPH' command to switch to a graph.",
            "Using graph 'G'\nSemantic Check Fails: The vertex type Persn does not exist.",
            "Using graph 'G'\n\nType Check Error in query q1 (TYP-523): line 2, col 47\n"
            "An undefined variable Nope in current scope\n"
            "Saved as draft query with type/semantic error: [q1].",
        ):
            with self.subTest(output=output):
                self.mock_conn.gsql.return_value = output
                self.assert_error(await install_query(query_text="CREATE QUERY q1() FOR GRAPH G { PRINT 1; }"))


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
            {"vertex_type": "Person", "limit": 0},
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


class TestGetRunningQueries(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_lists_queries(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getRunningQueries.return_value = {
            "error": False,
            "message": "",
            "results": [
                {"requestid": "1.RESTPP_1_1.1.N", "url": "/query/TestGraph/slow", "elapsedTime": 5000},
            ],
        }

        resp = self.assert_success(await get_running_queries())
        self.assertEqual(resp["data"]["count"], 1)
        self.assertEqual(resp["data"]["queries"][0]["requestid"], "1.RESTPP_1_1.1.N")

    @patch(PATCH_TARGET)
    async def test_nothing_running(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getRunningQueries.return_value = {"error": False, "results": []}

        resp = self.assert_success(await get_running_queries())
        self.assertEqual(resp["data"]["count"], 0)

    @patch(PATCH_TARGET)
    async def test_error(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getRunningQueries.side_effect = TigerGraphException("denied", "REST-10016")

        self.assert_error(await get_running_queries())


class TestAbortQuery(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_one_request_id(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.abortQuery.return_value = {
            "error": False,
            "results": [{"aborted_queries": [{"requestid": "1.RESTPP_1_1.1.N"}]}],
        }

        resp = self.assert_success(await abort_query(request_id="1.RESTPP_1_1.1.N"))
        self.mock_conn.abortQuery.assert_awaited_once_with(request_id="1.RESTPP_1_1.1.N")
        result = resp["data"]["results"][0]
        self.assertEqual(result["request_id"], "1.RESTPP_1_1.1.N")
        self.assertEqual(result["result"][0]["aborted_queries"][0]["requestid"], "1.RESTPP_1_1.1.N")

    @patch(PATCH_TARGET)
    async def test_several_request_ids(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.abortQuery.return_value = {"error": False, "results": []}

        # TigerGraph takes one request ID per call, so each is sent on its own.
        self.assert_success(await abort_query(request_id=["a", "b", "a"]))
        self.assertEqual(
            [c.kwargs["request_id"] for c in self.mock_conn.abortQuery.await_args_list],
            ["a", "b"],
        )

    @patch(PATCH_TARGET)
    async def test_partial_failure(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.abortQuery.side_effect = [
            {"error": False, "results": []},
            TigerGraphException("denied", "REST-10016"),
        ]

        resp = self.assert_success(await abort_query(request_id=["a", "b"]))
        self.assertEqual([r["request_id"] for r in resp["data"]["results"]], ["a"])
        self.assertEqual(resp["data"]["failed"][0]["request_id"], "b")

    @patch(PATCH_TARGET)
    async def test_all(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.abortQuery.return_value = {"error": False, "results": []}

        resp = self.assert_success(await abort_query(request_id="all"))
        self.mock_conn.abortQuery.assert_awaited_once_with(request_id="all")
        self.assertIn("all running queries", resp["summary"])

    @patch(PATCH_TARGET)
    async def test_missing_request_id_never_aborts_everything(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        for bad in ("", "  ", [], ["a", ""], None, ["all", "a"]):
            with self.subTest(request_id=bad):
                self.assert_error(await abort_query(request_id=bad))
        self.mock_conn.abortQuery.assert_not_called()

    @patch(PATCH_TARGET)
    async def test_error(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.abortQuery.side_effect = TigerGraphException("denied", "REST-10016")

        resp = self.assert_error(await abort_query(request_id="a"))
        self.assertIn("denied", resp["error"])

    def test_classification(self):
        self.assertIn("tigergraph__get_running_queries", READ_ONLY)
        self.assertIn("tigergraph__abort_query", DESTRUCTIVE)


if __name__ == "__main__":
    unittest.main()
