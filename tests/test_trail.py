import unittest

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

    def test_source_and_passage_identifiers(self):
        sources, passages = read_table("sources.tsv"), read_table("passages.tsv")
        self.assertEqual(len({s["id"] for s in sources}), len(sources))
        self.assertEqual(len({p["id"] for p in passages}), len(passages))
        self.assertEqual({p["source"] for p in passages}, {s["id"] for s in sources})
        self.assertTrue(
            all(s["url"].startswith("https://") and s["park"] in PARKS for s in sources)
        )


if __name__ == "__main__":
    unittest.main()
