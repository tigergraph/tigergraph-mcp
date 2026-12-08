"""Tests for validate_schema_names in tigergraph_mcp.tools.schema_tools."""

import unittest

from tests.mcp import MCPToolTestBase
from tigergraph_mcp.tools.schema_tools import validate_schema_names


class TestValidateSchemaNames(MCPToolTestBase):
    """Tests for validate_schema_names tool."""

    async def test_clean_schema_passes(self):
        result = await validate_schema_names(
            graph_name="SocialGraph",
            vertex_types=[
                {
                    "name": "Person",
                    "attributes": [
                        {"name": "full_name", "type": "STRING"},
                        {"name": "age", "type": "INT"},
                    ],
                },
                {
                    "name": "Company",
                    "attributes": [
                        {"name": "title", "type": "STRING"},
                    ],
                },
            ],
            edge_types=[
                {
                    "name": "WORKS_AT",
                    "attributes": [
                        {"name": "since_year", "type": "INT"},
                        {"name": "role", "type": "STRING"},
                    ],
                },
                {
                    "name": "KNOWS",
                    "attributes": [
                        {"name": "since_year", "type": "INT"},
                    ],
                },
            ],
        )
        resp = self.assert_success(result)
        self.assertTrue(resp["data"]["valid"])
        self.assertEqual(resp["data"]["problem_count"], 0)
        self.assertEqual(resp["data"]["problems"], [])

    async def test_reserved_keywords(self):
        result = await validate_schema_names(
            graph_name="SELECT",
            vertex_types=[
                {
                    "name": "WHERE",
                    "attributes": [{"name": "count", "type": "INT"}],
                }
            ],
            edge_types=[
                {
                    "name": "FROM",
                    "attributes": [{"name": "sum", "type": "FLOAT"}],
                }
            ],
        )
        resp = self.assert_success(result)
        self.assertFalse(resp["data"]["valid"])
        problems = resp["data"]["problems"]
        locations = {p["location"]: p for p in problems}

        self.assertEqual(locations["graph_name"]["type"], "reserved_keyword")
        self.assertEqual(locations["graph_name"]["name"], "SELECT")

        self.assertEqual(locations["vertex_type"]["type"], "reserved_keyword")
        self.assertEqual(locations["vertex_type"]["name"], "WHERE")

        self.assertEqual(locations["vertex_type.WHERE.attribute"]["type"], "reserved_keyword")
        self.assertEqual(locations["vertex_type.WHERE.attribute"]["name"], "count")

        self.assertEqual(locations["edge_type"]["type"], "reserved_keyword")
        self.assertEqual(locations["edge_type"]["name"], "FROM")

        self.assertEqual(locations["edge_type.FROM.attribute"]["type"], "reserved_keyword")
        self.assertEqual(locations["edge_type.FROM.attribute"]["name"], "sum")

    async def test_case_insensitive_duplicate_type_names(self):
        result = await validate_schema_names(
            graph_name="SocialGraph",
            vertex_types=[
                {"name": "Person", "attributes": []},
                {"name": "person", "attributes": []},
            ],
            edge_types=[
                {"name": "PERSON", "attributes": []},
                {"name": "Knows", "attributes": []},
                {"name": "knows", "attributes": []},
            ],
        )
        resp = self.assert_success(result)
        self.assertFalse(resp["data"]["valid"])
        dup_problems = [p for p in resp["data"]["problems"] if p["type"] == "duplicate_name"]
        self.assertEqual(len(dup_problems), 3)
        self.assertEqual(
            [(p["location"], p["name"]) for p in dup_problems],
            [
                ("vertex_type", "person"),
                ("edge_type", "PERSON"),
                ("edge_type", "knows"),
            ],
        )

    async def test_duplicate_vertex_attributes(self):
        result = await validate_schema_names(
            graph_name="SocialGraph",
            vertex_types=[
                {
                    "name": "Person",
                    "attributes": [
                        {"name": "w", "type": "INT"},
                        {"name": "w", "type": "INT"},
                        {"name": "W", "type": "FLOAT"},
                    ],
                }
            ],
        )
        resp = self.assert_success(result)
        self.assertFalse(resp["data"]["valid"])
        problems = resp["data"]["problems"]
        self.assertEqual(len(problems), 2)
        for p in problems:
            self.assertEqual(p["type"], "duplicate_name")
            self.assertEqual(p["location"], "vertex_type.Person.attribute")

    async def test_duplicate_edge_attributes(self):
        result = await validate_schema_names(
            graph_name="SocialGraph",
            vertex_types=[{"name": "Person", "attributes": []}],
            edge_types=[
                {
                    "name": "KNOWS",
                    "attributes": [
                        {"name": "w", "type": "FLOAT"},
                        {"name": "w", "type": "FLOAT"},
                        {"name": "W", "type": "INT"},
                    ],
                }
            ],
        )
        resp = self.assert_success(result)
        self.assertFalse(resp["data"]["valid"])
        problems = resp["data"]["problems"]
        self.assertEqual(len(problems), 2)
        for p in problems:
            self.assertEqual(p["type"], "duplicate_name")
            self.assertEqual(p["location"], "edge_type.KNOWS.attribute")


if __name__ == "__main__":
    unittest.main()
