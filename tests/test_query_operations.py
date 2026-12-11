"""Tests for background runs, installs, statistics and path finding."""

import unittest
from unittest.mock import patch

from pyTigerGraph.common.exception import TigerGraphException

from tests.mcp import MCPToolTestBase
from tigergraph_mcp.tool_annotations import DESTRUCTIVE, READ_ONLY
from tigergraph_mcp.tools.query_tools import (
    find_all_paths,
    find_shortest_path,
    get_query_install_status,
    get_query_result,
    get_query_statistics,
    get_query_status,
    install_queries,
    run_installed_query,
    run_installed_query_async,
    RunInstalledQueryToolInput,
)

PATCH_TARGET = "tigergraph_mcp.tools.query_tools.get_connection"
RID = "16842763.RESTPP_1_1.1700000000000.N"


class TestBackgroundRun(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_async_tool_returns_request_id(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInstalledQuery.return_value = RID

        resp = self.assert_success(
            await run_installed_query_async(query_name="slow", params={"k": 1}, timeout_ms=5000))
        self.assertEqual(resp["data"]["request_id"], RID)
        args = self.mock_conn.runInstalledQuery.await_args
        self.assertEqual(args.args, ("slow", {"k": 1}))
        self.assertTrue(args.kwargs["runAsync"])
        self.assertTrue(args.kwargs["usePost"])
        self.assertEqual(args.kwargs["timeout"], 5000)

    @patch(PATCH_TARGET)
    async def test_async_tool_rejects_bad_limit(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.assert_error(await run_installed_query_async(query_name="slow", thread_limit=0))
        self.mock_conn.runInstalledQuery.assert_not_awaited()

    @patch(PATCH_TARGET)
    async def test_sync_tool_waits_for_result(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.runInstalledQuery.return_value = [{"n": 1}]

        resp = self.assert_success(await run_installed_query(query_name="q"))
        self.assertEqual(resp["data"]["result"], [{"n": 1}])
        self.assertNotIn("runAsync", self.mock_conn.runInstalledQuery.await_args.kwargs)

    async def test_sync_tool_has_no_background_option(self):
        self.assertNotIn("run_async", RunInstalledQueryToolInput.model_fields)

    @patch(PATCH_TARGET)
    async def test_status_of_one(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.checkQueryStatus.return_value = [{"requestid": RID, "status": "running"}]

        resp = self.assert_success(await get_query_status(request_id=RID))
        self.mock_conn.checkQueryStatus.assert_awaited_once_with(RID)
        self.assertEqual(resp["data"]["status"][0]["status"], "running")

    @patch(PATCH_TARGET)
    async def test_status_of_all(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.checkQueryStatus.return_value = []

        self.assert_success(await get_query_status())
        self.mock_conn.checkQueryStatus.assert_awaited_once_with("")

    @patch(PATCH_TARGET)
    async def test_result(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryResult.return_value = [{"count": 3}]

        resp = self.assert_success(await get_query_result(request_id=RID))
        self.assertEqual(resp["data"]["result"], [{"count": 3}])

    @patch(PATCH_TARGET)
    async def test_result_while_running_is_an_error(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryResult.side_effect = TigerGraphException(
            f"Unable to retrieve result for query {RID}", "REST-1000")

        resp = self.assert_error(await get_query_result(request_id=RID))
        self.assertTrue(any("get_query_status" in s for s in resp["suggestions"]))

    async def test_result_needs_request_id(self):
        self.assert_error(await get_query_result(request_id=" "))


class TestInstallQueries(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_starts_install(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.installQueries.return_value = {"requestId": "r1", "message": "started"}

        resp = self.assert_success(await install_queries(query_names=["q1", "q2"], force=True))
        self.mock_conn.installQueries.assert_awaited_once_with(["q1", "q2"], flag="-force", wait=False)
        self.assertEqual(resp["data"]["request_id"], "r1")

    @patch(PATCH_TARGET)
    async def test_all(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.installQueries.return_value = {"requestId": "r1"}

        self.assert_success(await install_queries(query_names=["all"]))
        self.mock_conn.installQueries.assert_awaited_once_with(["all"], flag=None, wait=False)

    @patch(PATCH_TARGET)
    async def test_bad_names_rejected(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        for bad in ([], [""], ["q1; DROP ALL"]):
            with self.subTest(names=bad):
                self.assert_error(await install_queries(query_names=bad))
        self.mock_conn.installQueries.assert_not_called()

    @patch(PATCH_TARGET)
    async def test_old_server(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.installQueries.side_effect = TigerGraphException(
            "This function is only supported on versions of TigerGraph >= 4.1.0.", 0)

        resp = self.assert_error(await install_queries(query_names=["q1"]))
        self.assertIn("4.1.0", resp["error"])

    @patch(PATCH_TARGET)
    async def test_status(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getQueryInstallationStatus.return_value = {"message": "SUCCESS"}

        resp = self.assert_success(await get_query_install_status(request_id="r1"))
        self.assertEqual(resp["data"]["status"], {"message": "SUCCESS"})


class TestQueryStatistics(MCPToolTestBase):

    @patch(PATCH_TARGET)
    async def test_success(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getStatistics.return_value = {"/query/G/q1": {"CompletedRequests": 4}}

        resp = self.assert_success(await get_query_statistics(seconds=30, segments=5))
        self.mock_conn.getStatistics.assert_awaited_once_with(seconds=30, segments=5)
        self.assertIn("/query/G/q1", resp["data"]["statistics"])

    @patch(PATCH_TARGET)
    async def test_segments_left_out_when_not_given(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.getStatistics.return_value = {}

        resp = self.assert_success(await get_query_statistics())
        self.mock_conn.getStatistics.assert_awaited_once_with(seconds=10)
        self.assertIn("No queries ran", resp["summary"])

    @patch(PATCH_TARGET)
    async def test_bounds(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        for kwargs in ({"seconds": 0}, {"seconds": 60}, {"seconds": 10, "segments": 101}):
            with self.subTest(**kwargs):
                self.assert_error(await get_query_statistics(**kwargs))
        self.mock_conn.getStatistics.assert_not_called()


class TestPaths(MCPToolTestBase):

    SRC = [{"vertex_type": "Person", "vertex_id": "alice"}]
    TGT = [{"vertex_type": "Person", "vertex_id": 7}]

    @patch(PATCH_TARGET)
    async def test_shortest_path(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.shortestPath.return_value = [
            {"vertices": [{"v_id": "alice"}, {"v_id": "7"}], "edges": [{"e_type": "KNOWS"}]}]

        resp = self.assert_success(await find_shortest_path(
            sources=self.SRC, targets=self.TGT, max_length=4, all_shortest_paths=True,
            edge_filters=[{"type": "KNOWS", "condition": "since > 2020"}]))
        args = self.mock_conn.shortestPath.await_args
        self.assertEqual(args.args, ([("Person", "alice")], [("Person", 7)]))
        self.assertEqual(args.kwargs["maxLength"], 4)
        self.assertTrue(args.kwargs["allShortestPaths"])
        self.assertEqual(args.kwargs["edgeFilters"], [{"type": "KNOWS", "condition": "since > 2020"}])
        self.assertIsNone(args.kwargs["vertexFilters"])
        self.assertEqual(resp["data"]["vertex_count"], 2)
        self.assertEqual(resp["data"]["edge_count"], 1)

    @patch(PATCH_TARGET)
    async def test_no_path(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.shortestPath.return_value = [{"vertices": [], "edges": []}]

        resp = self.assert_success(await find_shortest_path(sources=self.SRC, targets=self.TGT))
        self.assertIn("No path", resp["summary"])

    @patch(PATCH_TARGET)
    async def test_all_paths(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        self.mock_conn.allPaths.return_value = [{"vertices": [{"v_id": "a"}], "edges": []}]

        self.assert_success(await find_all_paths(sources=self.SRC, targets=self.TGT, max_length=3))
        self.assertEqual(self.mock_conn.allPaths.await_args.kwargs["maxLength"], 3)

    @patch(PATCH_TARGET)
    async def test_invalid_input(self, mock_gc):
        mock_gc.return_value = self.mock_conn
        cases = [
            {"sources": [], "targets": self.TGT},
            {"sources": [{"vertex_type": "Person"}], "targets": self.TGT},
            {"sources": [{"vertex_type": "Bad Type", "vertex_id": 1}], "targets": self.TGT},
            {"sources": self.SRC, "targets": self.TGT, "max_length": 0},
            {"sources": self.SRC, "targets": self.TGT, "vertex_filters": [{"type": "Person"}]},
        ]
        for kwargs in cases:
            with self.subTest(kwargs=kwargs):
                self.assert_error(await find_shortest_path(**kwargs))
        self.assert_error(await find_all_paths(sources=self.SRC, targets=self.TGT, max_length=None))
        self.mock_conn.shortestPath.assert_not_called()
        self.mock_conn.allPaths.assert_not_called()


class TestClassification(unittest.TestCase):

    def test_reads_are_read_only(self):
        for name in ("get_query_status", "get_query_result", "get_query_install_status",
                     "get_query_statistics", "find_shortest_path", "find_all_paths",
                     "get_server_info"):
            self.assertIn(f"tigergraph__{name}", READ_ONLY)

    def test_install_is_a_write_but_not_destructive(self):
        self.assertNotIn("tigergraph__install_queries", READ_ONLY)
        self.assertNotIn("tigergraph__install_queries", DESTRUCTIVE)


if __name__ == "__main__":
    unittest.main()
