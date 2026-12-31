"""Tests for the keyword search behind discover_tools."""

import unittest

from tigergraph_mcp.tool_metadata import TOOL_METADATA, search_tools_by_keywords
from tigergraph_mcp.tools import get_all_tools


def search(task):
    return search_tools_by_keywords(task.split())


class TestToolSearch(unittest.TestCase):

    def assert_top(self, task, expected, within=3):
        top = search(task)[:within]
        self.assertIn(expected, top, f"{task!r} gave {top}")

    def test_common_words_match_nothing_on_their_own(self):
        # A substring match let "a" select nearly every tool.
        self.assertEqual(search("a the to how do I"), [])

    def test_no_match(self):
        self.assertEqual(search("xyzzy nonsense gibberish"), [])

    def test_whole_words_only(self):
        # "sour" is inside "source", and "ode" inside "node".
        self.assertEqual(search("sour ode"), [])

    def test_specific_word_wins_over_common_ones(self):
        self.assertEqual(search("abort the graph query")[0], "tigergraph__abort_query")

    def test_plural_and_verb_forms(self):
        self.assert_top("list running queries", "tigergraph__get_running_queries", within=1)
        self.assert_top("count vertices", "tigergraph__get_vertex_count", within=1)

    def test_synonyms(self):
        for task in ("cancel a slow running query", "kill the query", "stop a query that is stuck"):
            with self.subTest(task=task):
                self.assert_top(task, "tigergraph__abort_query", within=2)

    def test_ranked_examples(self):
        cases = {
            "add a node to the graph": "tigergraph__add_node",
            "delete edges": "tigergraph__delete_edges",
            "load data from a csv file": "tigergraph__run_loading_job_with_file",
            "find similar vectors": "tigergraph__search_top_k_similarity",
            "what is the schema of my graph": "tigergraph__show_graph_details",
        }
        for task, tool in cases.items():
            with self.subTest(task=task):
                self.assert_top(task, tool)

    def test_punctuation_is_ignored(self):
        self.assertEqual(search("abort?")[0], "tigergraph__abort_query")

    def test_order_is_stable(self):
        self.assertEqual(search("delete edges"), search("delete edges"))

    def test_metadata_examples_match_input_schema(self):
        tools = {t.name: t for t in get_all_tools(apply_filter=False)}
        for name, meta in TOOL_METADATA.items():
            self.assertIn(name, tools, f"TOOL_METADATA references unknown tool {name}")
            schema = getattr(tools[name], "input_schema", None) or tools[name].inputSchema
            props = set(schema.get("properties", {}).keys())
            required = set(schema.get("required", []))
            for idx, example in enumerate(meta.examples):
                params = example.get("parameters", {})
                with self.subTest(tool=name, example=idx):
                    extra = sorted(set(params.keys()) - props)
                    missing = sorted(required - set(params.keys()))
                    self.assertEqual(extra, [], f"Unexpected example keys for {name}: {extra}")
                    self.assertEqual(missing, [], f"Missing required example keys for {name}: {missing}")


if __name__ == "__main__":
    unittest.main()
