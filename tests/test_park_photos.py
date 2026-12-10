import base64
import html
import unittest

from streamlit.testing.v1 import AppTest

from engine import PARKS, ROOT


class ParkPhotoTest(unittest.TestCase):
    def test_switching_areas_changes_the_credited_photo(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        seen = set()
        for park, area in PARKS.items():
            with self.subTest(park=park):
                app.selectbox[0].select(park).run()
                self.assertFalse(app.exception)
                banner = next(m.value for m in app.markdown if "<figure>" in m.value)
                photo = area["photo"]
                data = (ROOT / "assets" / photo["file"]).read_bytes()
                self.assertNotIn(data, seen)
                seen.add(data)
                self.assertIn(base64.b64encode(data).decode(), banner)
                self.assertIn(f'alt="{html.escape(photo["alt"])}"', banner)
                self.assertIn(html.escape(photo["view"]), banner)
                self.assertIn(html.escape(photo["credit"]), banner)
                self.assertIn(html.escape(photo["source"]), banner)
