"""Tests for tigergraph_mcp.tools.discovery_tools."""

import unittest

from tests.mcp import MCPToolTestBase
from tigergraph_mcp import tool_filter
from tigergraph_mcp.tools.discovery_tools import (
    discover_tools,
    get_workflow,
    get_tool_info,
)


class TestDiscoverTools(MCPToolTestBase):

    async def test_finds_relevant_tools(self):
        result = await discover_tools(task_description="create a graph with vertices")
        resp = self.assert_success(result)
        self.assertIn("recommended_tools", resp["data"])

    async def test_no_match(self):
        result = await discover_tools(task_description="xyzzy nonsense gibberish")
        resp = self.assert_success(result)
        # Finding nothing is not a failure, and it must not read like one.
        self.assertEqual(resp["data"]["recommended_tools"], [])
        self.assertNotIn("error", resp["summary"].lower())

    async def test_category_filter(self):
        result = await discover_tools(
            task_description="schema vertex edge",
            category="schema",
        )
        resp = self.assert_success(result)
        if "recommended_tools" in resp.get("data", {}):
            for tool in resp["data"]["recommended_tools"]:
                self.assertEqual(tool["category"], "schema")

    async def test_limit(self):
        result = await discover_tools(
            task_description="graph query data loading",
            limit=2,
        )
        resp = self.assert_success(result)
        if "recommended_tools" in resp.get("data", {}):
            self.assertLessEqual(len(resp["data"]["recommended_tools"]), 2)


class TestGetWorkflow(MCPToolTestBase):

    async def test_valid_workflow(self):
        result = await get_workflow(workflow_type="setup_connection")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["workflow_type"], "setup_connection")
        self.assertIn("steps", resp["data"])

    async def test_unknown_workflow(self):
        result = await get_workflow(workflow_type="nonexistent_workflow")
        resp = self.assert_error(result)
        self.assertIn("nonexistent_workflow", str(resp))
        self.assertIn("setup_connection", str(resp))


class TestGetToolInfo(MCPToolTestBase):

    async def test_valid_tool(self):
        result = await get_tool_info(tool_name="tigergraph__show_graph_details")
        resp = self.assert_success(result)
        self.assertEqual(resp["data"]["tool_name"], "tigergraph__show_graph_details")
        self.assertIn("use_cases", resp["data"])

    async def test_unknown_tool(self):
        result = await get_tool_info(tool_name="tigergraph__nonexistent")
        resp = self.assert_error(result)
        self.assertIn("not found", resp["summary"].lower())


WRITE_TOOLS = {
    "tigergraph__add_node",
    "tigergraph__add_nodes",
    "tigergraph__add_edge",
    "tigergraph__add_edges",
    "tigergraph__create_graph",
}


class TestDiscoveryHonoursToolFilter(MCPToolTestBase):
    """A server started with --allowed-tools must not recommend what it refuses."""

    def setUp(self):
        super().setUp()
        tool_filter.configure(allowed="read-only")
        self.addCleanup(tool_filter.configure, None, None)

    def _names(self, items):
        return {i["tool_name"] for i in items}

    async def test_discover_tools_drops_withheld_tools(self):
        result = await discover_tools(
            task_description="add a node to the graph", limit=20
        )
        resp = self.assert_success(result)
        tools = resp["data"]["recommended_tools"]
        self.assertTrue(tools, "read-only should still match something")
        served = tool_filter.served_names()
        self.assertTrue(self._names(tools) <= served)
        for tool in tools:
            self.assertTrue(set(tool["related_tools"]) <= served, tool)

    async def test_discover_tools_limit_counts_only_served(self):
        result = await discover_tools(task_description="graph", limit=3)
        resp = self.assert_success(result)
        self.assertEqual(len(resp["data"]["recommended_tools"]), 3)

    async def test_nothing_served_matches_is_an_empty_success(self):
        result = await discover_tools(task_description="insert vertex", category="data")
        resp = self.assert_success(result)
        self.assertTrue(
            self._names(resp["data"]["recommended_tools"]).isdisjoint(WRITE_TOOLS)
        )

    async def test_get_tool_info_for_withheld_tool_is_an_error(self):
        self.assert_error(await get_tool_info(tool_name="tigergraph__add_node"))

    async def test_get_tool_info_hides_withheld_related_tools(self):
        resp = self.assert_success(
            await get_tool_info(tool_name="tigergraph__show_graph_details")
        )
        served = tool_filter.served_names()
        self.assertTrue(set(resp["data"]["related_tools"]) <= served)
        self.assertTrue(set(resp["data"]["common_next_steps"]) <= served)

    async def test_get_workflow_marks_withheld_steps(self):
        resp = self.assert_success(await get_workflow(workflow_type="load_data"))
        steps = resp["data"]["steps"]
        self.assertEqual(resp["data"]["total_steps"], len(steps))
        served = tool_filter.served_names()
        for step in steps:
            if step["tool"] in served:
                self.assertNotIn("available", step)
            else:
                self.assertIs(step["available"], False)
        self.assertTrue(resp["data"]["unavailable_tools"])


class TestDiscoveryUnfiltered(MCPToolTestBase):

    async def test_workflow_has_no_unavailable_marks(self):
        resp = self.assert_success(await get_workflow(workflow_type="load_data"))
        self.assertNotIn("unavailable_tools", resp["data"])
        for step in resp["data"]["steps"]:
            self.assertNotIn("available", step)

    async def test_write_tools_are_recommended_when_served(self):
        result = await discover_tools(task_description="add a node to the graph", limit=20)
        resp = self.assert_success(result)
        names = {t["tool_name"] for t in resp["data"]["recommended_tools"]}
        self.assertTrue(names & WRITE_TOOLS)


if __name__ == "__main__":
    unittest.main()
