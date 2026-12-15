import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import PARKS, TrailIndex, read_table


class FieldGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = TrailIndex()

    def test_no_cross_park_citations(self):
        for park in PARKS:
            for i, _ in self.index.search("food and water for a camping trip", park):
                self.assertEqual(self.index.rows[i]["park"], park)

    def test_fee_question_requires_price_evidence(self):
        result = self.index.answer("How much is a drone pilot license?", "smokies")
        self.assertEqual(result.status, "unsupported")
        self.assertEqual(result.citations, [])

    def test_current_conditions_refer_to_land_manager(self):
        self.assertEqual(
            self.index.answer("Is the river safe to cross today?", "linville").status,
            "conditions",
        )

    def test_weak_first_hit_does_not_hide_campsite_setback(self):
        result = self.index.answer(
            "How far from a stream should I pitch a tent?", "shenandoah"
        )
        self.assertEqual(result.citations[0]["id"], "shen-distance")

    def test_ticket_rules_do_not_establish_refund_policy(self):
        result = self.index.answer(
            "Can I get a ticket refunded after missing my hike?", "shenandoah"
        )
        self.assertEqual(result.status, "unsupported")

    def test_visitor_questions_use_all_sections_and_stay_in_area(self):
        questions = {
            "Entrance fees": "What does it cost to get in?",
            "Parking": "Where can I park?",
            "Popular hikes": "Which trails are most frequently hiked?",
            "Featured hikes": "Which trails are most frequently hiked?",
        }
        for park, area in PARKS.items():
            for section, ids in area["visit"].items():
                with self.subTest(park=park, section=section):
                    answer = self.index.answer(questions[section], park)
                    self.assertEqual(answer.status, "answered")
                    self.assertEqual([c["id"] for c in answer.citations], ids)
                    self.assertTrue(all(c["park"] == park for c in answer.citations))
                    if section == "Featured hikes":
                        self.assertIn("rankings unavailable", answer.mode)

    def test_parking_questions_keep_their_intent(self):
        named = self.index.answer(
            "Where do I park for Lower Cascades at Hanging Rock?", "pilot"
        )
        self.assertEqual(named.citations[0]["id"], "lower-cascades-lot")
        self.assertIn("2143 Hall Road", named.citations[0]["passage"])
        combined = self.index.answer(
            "What are the entrance fees and most popular hikes?", "hanging"
        )
        self.assertEqual(
            [c["id"] for c in combined.citations],
            ["hanging-entry", "hanging-popular", "hanging-summit"],
        )
        self.assertEqual(
            self.index.answer("Is the summit parking lot full?", "pilot").status,
            "conditions",
        )

    def test_source_and_passage_identifiers(self):
        sources, passages = read_table("sources.tsv"), read_table("passages.tsv")
        self.assertEqual(len({s["id"] for s in sources}), len(sources))
        self.assertEqual(len({p["id"] for p in passages}), len(passages))
        self.assertEqual({p["source"] for p in passages}, {s["id"] for s in sources})
        self.assertTrue(
            all(s["url"].startswith("https://") and s["park"] in PARKS for s in sources)
        )
        self.assertTrue(
            all(
                p["excerpt"].strip() and p["excerpt"].strip() != p["passage"].strip()
                for p in passages
            )
        )

    def test_embedding_cache_reuses_unchanged_passages(self):
        sources = read_table("sources.tsv")
        passages = read_table("passages.tsv")
        subset = passages[:5]
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "embeddings.npz"
            with patch.object(
                self.index.encoder,
                "passage_embed",
                wraps=self.index.encoder.passage_embed,
            ) as embed:
                TrailIndex(
                    sources=sources,
                    passages=subset,
                    encoder=self.index.encoder,
                    cache_path=cache,
                )
                self.assertEqual(embed.call_count, 1)
                self.assertEqual(len(embed.call_args.args[0]), 5)

                TrailIndex(
                    sources=sources,
                    passages=subset,
                    encoder=self.index.encoder,
                    cache_path=cache,
                )
                self.assertEqual(embed.call_count, 1)

                TrailIndex(
                    sources=sources,
                    passages=passages[:6],
                    encoder=self.index.encoder,
                    cache_path=cache,
                )
                self.assertEqual(embed.call_count, 2)
                self.assertEqual(len(embed.call_args.args[0]), 1)


if __name__ == "__main__":
    unittest.main()
