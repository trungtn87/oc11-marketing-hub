import base64
import io
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hub import APPROVED, DEFAULT, DRAFT, FONT, POSTED, Hub, Problem


def png(size, color):
    image = Image.new("RGB", size, color)
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


class Workflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.hub = Hub(self.root)
        self.menu = dict(name="Ốc hương xào bơ tỏi", price=85000, unit="phần", active=True)
        self.item = self.run_action("menu", **self.menu)
        self.original = png((400, 300), "navy")
        self.photo = self.run_action("asset", item=self.item, source="Ảnh kiểm thử", rights=True,
                                     image=base64.b64encode(self.original).decode())
        self.run_action("logo", image=base64.b64encode(png((95, 60), "red")).decode())
        self.post = self.run_action("create", item=self.item, asset=self.photo)

    def run_action(self, action, **data):
        return self.hub.run(action, data)

    def view(self):
        return self.run_action("view", id=self.post)

    def act(self, action, **data):
        return self.run_action(action, id=self.post, rev=self.view()["rev"], **data)

    def test_stale_exports_independent_and_archive(self):
        for action in ("copy", "download"):
            with self.subTest(action=action):
                self.run_action("menu", id=self.item, **self.menu)
                self.act("approve")
                old = self.view()
                self.run_action("menu", id=self.item, **(self.menu | {"price": 90000}))
                with self.assertRaisesRegex(Problem, "Giá đã đổi"):
                    self.run_action(action, id=self.post, rev=old["rev"])
                fresh = self.view()
                self.assertEqual(fresh["state"], DRAFT)
                self.assertNotEqual(old["jpeg"], fresh["jpeg"])
                self.act("approve")
                self.assertIn("90.000đ/phần", self.act("copy"))
                self.assertEqual(self.act("download"), fresh["jpeg"])
                self.assertEqual(self.view()["state"], APPROVED)
        with self.assertRaises(Problem):
            self.act("publish", confirmed=False)
        self.act("publish", confirmed=True)
        frozen = self.view()
        self.run_action("menu", id=self.item, **self.menu)
        self.hub = Hub(self.root)
        self.assertEqual(self.view(), frozen)
        self.assertEqual(frozen["state"], POSTED)
        with self.assertRaises(Problem):
            self.act("edit", **DEFAULT)
        self.assertEqual((self.root / frozen["facts"]["photo"]).read_bytes(), self.original)
        with sqlite3.connect(self.root / "hub.sqlite3") as db:
            self.assertEqual({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")},
                             {"menu_items", "assets", "posts", "settings"})

    def test_rights_and_availability(self):
        for action in ("copy", "download"):
            for change in ("rights", "active"):
                self.act("approve")
                if change == "rights":
                    self.run_action("rights", id=self.photo, rights=False)
                else:
                    self.run_action("menu", id=self.item, **(self.menu | {"active": False}))
                self.assertEqual(self.view()["state"], DRAFT)
                for blocked in [action, "approve"]:
                    with self.assertRaises(Problem):
                        self.act(blocked)
                with self.assertRaises(Problem):
                    self.run_action("create", item=self.item, asset=self.photo)
                self.run_action("rights", id=self.photo, rights=True)
                self.run_action("menu", id=self.item, **self.menu)

    def test_edits_name_unit_and_logo(self):
        for key, value in [("lead","Mời cả nhà!"), ("x",20), ("overlay",False)]:
            self.act("approve")
            self.act("edit", **(self.view()["layout"] | {key:value}))
            self.assertEqual(self.view()["state"], DRAFT)
            with self.assertRaises(Problem):
                self.act("download")
        for field,value in [("name","Ốc hấp"), ("unit","đĩa")]:
            self.act("approve")
            self.menu[field]=value
            self.run_action("menu", id=self.item, **self.menu)
            self.assertEqual(self.view()["state"], DRAFT)
        self.act("approve")
        self.run_action("logo", image=base64.b64encode(png((30, 30), "green")).decode())
        self.assertEqual(self.view()["state"], DRAFT)

    def test_raster_logo_and_vietnamese(self):
        self.act("approve")
        self.run_action("menu", id=self.item, **(self.menu | {"price": 90000}))
        preview = self.view()
        self.act("approve")
        data = self.act("download")
        self.assertEqual(data, preview["jpeg"])
        image = Image.open(io.BytesIO(base64.b64decode(data)))
        self.assertEqual((image.format, image.size), ("JPEG", (1080,1080)))
        r,g,b = image.getpixel((1000, 60))
        self.assertTrue(r>240 and g<15 and b<15)
        # Compare each rasterized line, including Vietnamese marks, to an independent glyph mask.
        from PIL import ImageDraw, ImageChops
        for line,size,top in [("Ốc hương xào bơ tỏi",62,892),("90.000đ/phần",46,990)]:
            mask=Image.new("L",(1080,85))
            font=ImageFont.truetype(str(FONT),size)
            ImageDraw.Draw(mask).text((44,0),line,font=font,fill=255,anchor="lt")
            expected=mask.point(lambda v:255 if v>128 else 0)
            actual=image.crop((0,top,1080,top+85)).convert("L").point(lambda v:255 if v>150 else 0)
            mismatch=ImageChops.difference(actual,expected).histogram()[255]
            self.assertLess(mismatch, expected.histogram()[255]*.025)
            for ch in set(line) - set(" "):
                self.assertNotEqual(bytes(font.getmask(ch)),bytes(font.getmask("\uffff")))


if __name__=="__main__":
    unittest.main()
