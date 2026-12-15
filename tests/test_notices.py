import unittest
from unittest.mock import patch

from notices import fetch_park_notices, parse_notices, supports_live_notices


class LiveNoticesTests(unittest.TestCase):
    def test_parses_nc_state_park_alerts(self):
        markup = """
        <div class="alert-box">
          <div class="message" role="alert">
            <strong class="alert-type">Falls Trail Closed</strong>
            <p>Closed for stair replacement.<a href="/x">More</a></p>
          </div>
        </div>
        """
        alerts = parse_notices(
            "https://www.ncparks.gov/state-parks/stone-mountain-state-park", markup
        )
        self.assertEqual(
            alerts,
            [{"title": "Falls Trail Closed", "description": "Closed for stair replacement. More"}],
        )

    def test_parses_virginia_know_before_you_go_without_boilerplate(self):
        markup = """
        <div id="know_before_you_go">
          <p><em>This content takes priority over any other information.</em></p>
          <p>The Visitor Center is closed for the season.</p>
          <p>Be sure to plan in advance for your trip.</p>
        </div>
        """
        alerts = parse_notices(
            "https://www.dcr.virginia.gov/state-parks/grayson-highlands", markup
        )
        self.assertEqual(
            alerts,
            [{"title": "", "description": "The Visitor Center is closed for the season."}],
        )

    def test_parses_usfs_alerts_and_prioritizes_area_matches(self):
        markup = """
        <ul>
          <li class="usa-card wfs-alert-flag information">
            <header><h3><a href="/a"><span>Unrelated Road Closure</span></a></h3></header>
            <div class="usa-card__body">Road closed in another district.</div>
          </li>
          <li class="usa-card wfs-alert-flag caution">
            <header><h3><a href="/b"><span>Shining Rock Bear Canisters</span></a></h3></header>
            <div class="usa-card__body">Hard-sided canisters required in Shining Rock Wilderness.</div>
          </li>
        </ul>
        """
        alerts = parse_notices(
            "https://www.fs.usda.gov/r08/northcarolina/alerts",
            markup,
            keywords=("Shining Rock Wilderness", "shining rock"),
        )
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["title"], "Shining Rock Bear Canisters")

    def test_supports_live_notices_and_fetch_wrapper(self):
        self.assertTrue(
            supports_live_notices(
                {"conditions": "https://www.ncparks.gov/state-parks/mount-mitchell-state-park"}
            )
        )
        self.assertFalse(
            supports_live_notices(
                {"conditions": "https://www.nps.gov/neri/planyourvisit/conditions.htm"}
            )
        )

        class FakeResponse:
            text = '<div class="message" role="alert"><strong class="alert-type">Ice</strong><p>Road closed.</p></div>'

            def raise_for_status(self):
                pass

        with patch("notices.requests.get", return_value=FakeResponse()):
            when, alerts = fetch_park_notices(
                {
                    "name": "Mount Mitchell",
                    "conditions": "https://www.ncparks.gov/state-parks/mount-mitchell-state-park",
                    "aliases": ["mount mitchell"],
                }
            )
        self.assertTrue(when.endswith("UTC"))
        self.assertEqual(alerts[0]["title"], "Ice")


if __name__ == "__main__":
    unittest.main()
