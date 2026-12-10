import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from catalog import ROOT, read_parks, read_table


class SourceRefreshTests(unittest.TestCase):
    def test_warm_app_picks_up_new_passages_and_source_edits(self):
        sources = read_table("sources.tsv")
        passages = read_table("passages.tsv")
        current = {
            "sources.tsv": sources,
            "passages.tsv": [p for p in passages if p["source"] != "smokies-cades"],
        }
        question = "How long does it take to drive the Cades Cove loop?"
        with patch("catalog.read_table", side_effect=current.__getitem__):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
            app.chat_input[0].set_value(question).run()
            self.assertFalse(app.exception)
            self.assertEqual(
                app.session_state["history"]["smokies"][-1][1].status, "unsupported"
            )

            current["passages.tsv"] = passages
            app.chat_input[0].set_value(question).run()
            self.assertEqual(
                app.session_state["history"]["smokies"][-1][1].citations[0]["id"],
                "cades-drive",
            )

            current["sources.tsv"] = [
                dict(s, title="Revised Cades Cove guide")
                if s["id"] == "smokies-cades"
                else s
                for s in sources
            ]
            app.chat_input[0].set_value(question).run()
            self.assertEqual(
                app.session_state["history"]["smokies"][-1][1].citations[0]["title"],
                "Revised Cades Cove guide",
            )
            self.assertFalse(app.exception)

    def test_warm_app_adds_a_new_area_to_the_selector_and_chat(self):
        parks = read_parks()
        older = {key: value for key, value in parks.items() if key != "hanging"}
        with patch("catalog.read_parks", return_value=older) as catalog:
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
            app.chat_input[0].set_value("Where can I park?").run()
            self.assertNotIn("Hanging Rock State Park", app.selectbox[0].options)
            catalog.return_value = parks
            app.run()
            app.selectbox[0].select("hanging").run()
            app.chat_input[0].set_value("Where do I park for Lower Cascades?").run()
            self.assertFalse(app.exception)
            answer = app.session_state["history"]["hanging"][-1][1]
            self.assertEqual(answer.citations[0]["id"], "lower-cascades-lot")
