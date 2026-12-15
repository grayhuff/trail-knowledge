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
            "passages.tsv": [
                p for p in passages if "cades cove" not in p["passage"].lower()
            ],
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

    def test_source_inspection_and_current_notices_flows(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
        app.selectbox[0].select("hanging").run()
        app.chat_input[0].set_value(
            "How long is the Moore's Wall Loop Trail and what is at the summit?"
        ).run()
        self.assertFalse(app.exception)
        answer = app.session_state["history"]["hanging"][-1][1]
        self.assertEqual(answer.status, "answered")
        self.assertEqual(answer.citations[0]["id"], "hanging-moores-wall")
        inspect = next(
            e for e in app.expander if e.label == "Inspect source passage"
        )
        captions = [c.value for c in inspect.caption]
        self.assertIn("Publisher excerpt", captions)
        self.assertIn("Indexed field note", captions)
        self.assertTrue(
            any(answer.citations[0]["excerpt"] in m.value for m in inspect.markdown)
        )

        app.chat_input[0].set_value("Is Kuwohi Road open today?").run()
        self.assertFalse(app.exception)
        live = app.session_state["history"]["hanging"][-1][1]
        self.assertEqual(live.status, "conditions")
        self.assertTrue(
            any(
                "Official information" in m.value
                and read_parks()[live.park]["conditions"] in m.value
                for m in app.markdown
            )
        )

    def test_sidebar_live_notices_and_brp_closure_link(self):
        sample = (
            "2026-12-15 00:45 UTC",
            [{"title": "Falls Trail Closed", "description": "Stair work underway."}],
        )
        with patch("notices.fetch_park_notices", return_value=sample):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
            app.selectbox[0].select("stone").run()
            btn = next(b for b in app.sidebar.button if b.label == "Load live notices")
            btn.click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("Fetched 2026-12-15 00:45 UTC" in c.value for c in app.sidebar.caption))
            self.assertTrue(any("Falls Trail Closed" in t.value for t in app.sidebar.text))

            app.selectbox[0].select("shining").run()
            app.chat_input[0].set_value("Is Black Balsam Road open today?").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["history"]["shining"][-1][1].status, "conditions")
            self.assertTrue(
                any("roadclosures.htm" in m.value for m in app.markdown)
            )
