import base64
import io
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hub import APPROVED, DRAFT, POSTED, SCHEMA, Hub
from media import FONT, Problem, ffmpeg_path, probe


def png(size, color):
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "PNG")
    return out.getvalue()


def encoded(data):
    return base64.b64encode(data).decode()


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.hub = Hub(self.root)
        self.menu = dict(name="Ốc hương xào bơ tỏi", price=85000, unit="phần", active=True)
        self.item = self.call("menu", **self.menu)
        self.original = png((400, 300), "navy")
        self.photo = self.call("asset", item=self.item, source="Ảnh kiểm thử", rights=True,
                               image=encoded(self.original))
        self.call("logo", image=encoded(png((95, 60), "red")))
        self.post = self.call("create", item=self.item, ids=[self.photo])

    def call(self, action, **data):
        return self.hub.run(action, data)

    def menu_edit(self, **changes):
        item = self.call("library")["items"][0]
        return self.call("menu", **(item | changes))

    def view(self):
        return self.call("view", id=self.post)

    def act(self, action, **data):
        return self.call(action, id=self.post, rev=self.view()["rev"], **data)

    def edit(self, **changes):
        p = self.view()
        self.act("edit", item=p["item"], ids=p["ids"], layout=p["layout"] | changes)

    def approve(self):
        urls = self.view()["urls"] or self.act("preview")["urls"]
        self.act("approve")
        self.assertEqual(urls, self.view()["urls"])
        return self.view()

    def test_price_opt_in_and_raster(self):
        self.edit(title=True, image_price=True, text_price=True)
        for action in ("copy", "download"):
            self.menu_edit(price=85000)
            old = self.approve()
            self.menu_edit(price=90000)
            with self.assertRaisesRegex(Problem, "Giá đã đổi"):
                self.call(action, id=self.post, rev=old["rev"])
            self.assertEqual(self.view()["state"], DRAFT)
            self.approve()
            self.assertIn("90.000đ/phần", self.act("copy"))
            result = self.act("download")
            self.assertEqual(self.view()["state"], APPROVED)
            image = Image.open(self.root / result["files"][0])
            self.assertEqual((image.format, image.size), ("JPEG", (1080, 1080)))
            r,g,b = image.getpixel((1000, 60))
            self.assertTrue(r>240 and g<15 and b<15)
            for line,size,top in [("Ốc hương xào bơ tỏi",58,886),("90.000đ/phần",46,964)]:
                mask = Image.new("L",(1080,75))
                font = ImageFont.truetype(str(FONT),size)
                ImageDraw.Draw(mask).text((44,0),line,font=font,fill=255,anchor="lt")
                expected = mask.point(lambda v:255 if v>128 else 0)
                actual = image.crop((0,top,1080,top+75)).convert("L").point(lambda v:255 if v>150 else 0)
                mismatch = ImageChops.difference(actual,expected).histogram()[255]
                self.assertLess(mismatch, expected.histogram()[255]*.025)
                for ch in set(line) - set(" "):
                    self.assertNotEqual(bytes(font.getmask(ch)),bytes(font.getmask("\uffff")))
            image.close()

    def test_hidden_price_and_menu_conflict(self):
        old = self.call("library")["items"][0]
        p = self.approve()
        self.assertNotIn("85.000", self.act("copy"))
        self.assertFalse(p["layout"]["title"] or p["layout"]["image_price"])
        self.menu_edit(price=90000, unit="đĩa")
        self.assertEqual(self.view(), p)
        self.act("download")
        with self.assertRaisesRegex(Problem, "cửa sổ khác"):
            self.call("menu", **(old | dict(name="Đổi tên")))
        self.assertEqual(self.call("library")["items"][0]["price"], 90000)
        self.menu_edit(price=None)
        self.assertEqual(self.view(), p)
        self.edit(text_price=True)
        with self.assertRaises(Problem):
            self.act("approve")

    def test_manual_prices_and_tokens(self):
        for text in ["Mời ăn 85.000đ/phần", "giá 85k", "85 000 VNĐ", "85000 đồng"]:
            self.edit(lead=text)
            with self.assertRaisesRegex(Problem, "giá nhập tay"):
                self.act("approve")
        self.edit(lead="Ghé quán Ốc 11 lúc 18h, giá {price}")
        self.approve()
        self.menu_edit(price=90000)
        self.approve()
        self.assertIn("90.000đ/phần", self.act("copy"))

    def test_rights_and_availability(self):
        for change in ("rights", "active"):
            self.approve()
            if change == "rights":
                self.call("rights", id=self.photo, rights=False)
            else:
                self.menu_edit(active=False)
            self.assertEqual(self.view()["state"], DRAFT)
            for action in ("copy","download","approve","preview"):
                with self.assertRaises(Problem):
                    self.act(action)
            with self.assertRaises(Problem):
                self.call("create", item=self.item, ids=[self.photo])
            self.call("rights", id=self.photo, rights=True)
            self.menu_edit(active=True)

    def test_edits_name_unit_and_logo(self):
        self.edit(text_price=True)
        for changes in [dict(lead="Mời cả nhà!"),dict(crops={str(self.photo):dict(x=20,y=50,zoom=120)}),dict(title=True)]:
            self.approve()
            self.edit(**changes)
            self.assertEqual(self.view()["state"], DRAFT)
            with self.assertRaises(Problem):
                self.act("download")
        for changes in [dict(name="Ốc hấp"),dict(unit="đĩa")]:
            self.approve()
            self.menu_edit(**changes)
            self.assertEqual(self.view()["state"], DRAFT)
        self.approve()
        self.call("logo", image=encoded(png((30, 30), "green")))
        self.assertEqual(self.view()["state"], DRAFT)

    def test_album_without_dish(self):
        other = self.call("asset", item=None, source="Bếp", rights=True, category="Bếp",
                          image=encoded(png((500,800),"white")))
        self.post = self.call("create", item=None, ids=[other,self.photo], topic=4)
        self.edit(ratio="4:5")
        self.approve()
        paths = self.act("download")["files"]
        self.assertEqual(len(paths), 2)
        for path, red in zip(paths, [255,0]):
            with Image.open(self.root / path) as image:
                self.assertEqual(image.size,(1080,1350))
                self.assertLess(abs(image.getpixel((500,500))[0]-red),3)
        self.call("rights", id=self.photo, rights=False)
        self.assertEqual(self.view()["state"],DRAFT)
        self.act("edit", item=None, ids=[other], layout=self.view()["layout"])
        self.approve()
        self.assertNotIn("Ốc hương",self.act("copy"))

    def test_archive_and_duplicate(self):
        self.edit(text_price=True)
        self.approve()
        with self.assertRaises(Problem):
            self.act("publish", confirmed=False)
        self.act("publish", confirmed=True)
        frozen = self.view()
        path = self.root / frozen["urls"][0][1:]
        jpg = path.read_bytes()
        self.menu_edit(price=90000)
        self.hub = Hub(self.root)
        new = self.act("duplicate")
        copy = self.call("view", id=new)
        self.assertIn("90.000đ",copy["body"])
        self.assertEqual(copy["state"],DRAFT)
        self.call("rights", id=self.photo, rights=False)
        self.assertTrue(self.call("view", id=self.act("duplicate"))["problem"])
        self.assertEqual(self.view(), frozen)
        self.assertEqual(path.read_bytes(),jpg)
        self.assertEqual(frozen["state"], POSTED)
        with self.assertRaises(Problem):
            self.edit(title=True)
        self.assertEqual((self.root / self.call("library")["assets"][0]["file"]).read_bytes(),self.original)

    def test_footer_templates(self):
        settings = self.call("library")["settings"]
        self.assertEqual(len(settings["templates"]),6)
        self.approve()
        settings["templates"][2]["lead"]="Rủ bạn nào!"
        self.call("settings",**settings)
        self.assertEqual(self.view()["state"],APPROVED)
        settings = self.call("library")["settings"]
        settings["phone"]="0123456789"
        self.call("settings",**settings)
        self.assertEqual(self.view()["state"],DRAFT)
        self.post=self.call("create",item=None,ids=[self.photo],topic=2)
        body=self.view()["body"]
        self.assertTrue(body.startswith("Rủ bạn nào!"))
        self.assertTrue(body.endswith("Liên hệ • 0123456789"))
        self.assertNotIn("Mở cửa",body)

    def test_profile_storage_and_export(self):
        self.approve()
        settings = self.call("library")["settings"]
        settings.update(brand={"name": "Ốc 11", "voice": "Thân mật", "avoid": "Hứa ưu đãi"})
        self.call("settings", **settings)
        with self.assertRaisesRegex(Problem, "Cài đặt vừa thay đổi"):
            self.call("settings", **settings)
        self.menu_edit(profile={"ingredients": "Ốc hương", "flavor": "Thơm bơ"})
        self.assertEqual(self.view()["state"], APPROVED)
        self.assertNotIn("Thơm bơ", self.act("copy"))
        ref = self.call("asset", item=self.item, source="Chụp tại quán", rights=True,
                        reference=True, image=encoded(self.original))
        self.call("asset", item=self.item, source="Chưa được phép", rights=False,
                  reference=True, image=encoded(self.original))
        self.hub = Hub(self.root)
        folder = self.root / "HoSo"
        self.assertEqual((folder / f"02_MonAn/Mon-0001/anh_mau/{ref}.png").read_bytes(), self.original)
        self.assertIn("Thân mật", (folder / "01_ThuongHieu/phong_cach_thuong_hieu.md").read_text(encoding="utf-8"))
        self.assertIn("Thơm bơ", self.call("library")["items"][0]["profile"]["flavor"])
        stream = io.BytesIO()
        self.hub.export_profiles(stream)
        with zipfile.ZipFile(stream) as archive:
            self.assertIn("01_ThuongHieu/logo.png", archive.namelist())
            self.assertEqual(len([n for n in archive.namelist() if "anh_mau/" in n]), 1)
            self.assertFalse(any("anh_thuc_te" in n or "XuatBan" in n for n in archive.namelist()))
            info = archive.read("02_MonAn/Mon-0001/thong_tin.md").decode()
            self.assertIn("Thơm bơ", info)
            self.assertNotIn("85000", info)
            self.assertNotIn("Chưa được phép", info)
        self.menu_edit(name="Ốc / xào: bơ tỏi", active=False)
        self.assertEqual(len(list((folder / "02_MonAn").glob("Mon-*"))), 1)
        stream = io.BytesIO()
        self.hub.export_profiles(stream)
        with zipfile.ZipFile(stream) as archive:
            self.assertFalse(any("Mon-0001" in n for n in archive.namelist()))

    def test_reference_only_and_revocation(self):
        self.approve()
        self.call("classify", id=self.photo, item=self.item, reference=True)
        self.assertEqual(self.view()["state"], DRAFT)
        self.assertIn("Ảnh mẫu", self.view()["problem"])
        for action in ("approve", "preview", "download", "copy"):
            with self.assertRaisesRegex(Problem, "Ảnh mẫu"):
                self.act(action)
        with self.assertRaisesRegex(Problem, "Ảnh mẫu"):
            self.call("create", item=None, ids=[self.photo])
        sample = self.root / "HoSo/02_MonAn/Mon-0001/anh_mau/1.png"
        self.assertTrue(sample.exists())
        self.call("rights", id=self.photo, rights=False)
        self.assertFalse(sample.exists())
        self.call("rights", id=self.photo, rights=True)
        self.assertTrue(sample.exists())
        self.call("classify", id=self.photo, item=self.item, reference=False)
        self.assertFalse(sample.exists())
        self.approve()
        self.act("publish", confirmed=True)
        history = self.view()
        self.call("classify", id=self.photo, item=self.item, reference=True)
        self.assertEqual(self.view(), history)
        self.assertTrue((self.root / "HoSo/08_XuatBan/Bai-1.md").is_file())
        self.assertIn("Ảnh mẫu",self.call("view", id=self.act("duplicate"))["problem"])

    def test_bad_reference_and_settings_recovery(self):
        with self.assertRaises(Problem):
            self.call("asset", item=None, source="x", image=encoded(self.original), reference=True, rights=True)
        with self.assertRaises(Problem):
            self.call("classify", id=self.photo, item=None, reference=True)
        with self.assertRaises(Problem):
            self.call("asset", item=self.item, source="x", kind="video", reference=True, rights=True)
        path = self.root / "HoSo/02_MonAn/Mon-0001/thong_tin.md"
        path.unlink()
        self.call("sync")
        self.assertTrue(path.is_file())

    def test_approval_before_role_migration(self):
        before = self.approve()
        with sqlite3.connect(self.root / "hub.sqlite3") as db:
            db.execute("ALTER TABLE menu_items DROP COLUMN profile")
            db.execute("ALTER TABLE assets DROP COLUMN reference")
        self.hub = Hub(self.root)
        self.assertEqual(self.view(), before)
        self.assertEqual(self.act("copy"), before["body"])
        self.assertEqual(self.call("library")["assets"][0]["reference"], 0)

    def test_upgrade(self):
        root=self.root / "previous"
        root.mkdir()
        layout=json.dumps(dict(x=12,y=30,zoom=125,overlay=True,lead="A",invite="B"))
        with sqlite3.connect(root / "hub.sqlite3") as db:
            db.executescript(SCHEMA)
            db.execute("INSERT INTO menu_items VALUES(1,'Cũ',85000,'phần',1)")
            db.execute("INSERT INTO assets VALUES(1,1,'images/old.jpg','quán',1)")
            facts=json.dumps(dict(item=1,name="Cũ",price=85000,unit="phần",active=1,asset=1,
                                  photo="images/old.jpg",source="quán",rights=1,logo=None))
            for state in [POSTED,APPROVED,DRAFT]:
                db.execute("INSERT INTO posts(item,asset,layout,state,facts,body,jpeg) VALUES(1,1,?,?,?,?,?)",
                           (layout,state,facts,"Cũ",b"archive" if state!=DRAFT else None))
        self.hub=Hub(root)
        self.hub=Hub(root)
        archived=self.view()
        self.assertEqual(archived["urls"],["data:image/jpeg;base64,"+encoded(b"archive")])
        self.assertEqual(archived["layout"]["crops"]["1"]["x"],12)
        self.assertEqual(self.call("copy",id=2,rev=1),"Cũ")
        self.menu_edit(price=92000)
        self.assertEqual(self.view(),archived)
        self.assertEqual(self.call("view",id=2)["state"],DRAFT)
        self.assertEqual(self.call("view",id=3)["ids"],[1])
        with sqlite3.connect(root/"hub.sqlite3") as db:
            self.assertEqual({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")},
                             {"menu_items","assets","posts","settings"})

    @unittest.skipUnless(ffmpeg_path(), "Requires FFmpeg")
    def test_reel_music_and_rights(self):
        def generate(name, args, kind):
            path=self.root/name
            subprocess.run([ffmpeg_path(),"-loglevel","error",*args,"-t","1.5",path],check=True)
            duration,audio=probe(path,kind)
            return self.call("asset", item=None, source="Thử", rights=True, kind=kind, file=name,
                             duration=duration, has_audio=audio)
        video=generate("sample.mp4",["-f","lavfi","-i","color=c=red:s=320x240:r=10","-f","lavfi","-i","sine=440"],"video")
        music=generate("music.wav",["-f","lavfi","-i","sine=330"],"audio")
        self.post=self.call("create",item=None,ids=[video])
        self.edit(music=music, start=0.2,end=1.1,subtitle="Ốc nóng")
        self.approve()
        path=self.root / self.act("download")["files"][0]
        duration,audio=probe(path,"video")
        self.assertTrue(audio)
        self.assertAlmostEqual(duration,0.9,delta=0.15)
        frame=subprocess.check_output([ffmpeg_path(),"-loglevel","error","-i",path,"-frames:v","1","-f","image2pipe","-vcodec","png","-"])
        self.assertEqual(Image.open(io.BytesIO(frame)).size,(1080,1920))
        self.call("rights",id=music,rights=False)
        with self.assertRaises(Problem):
            self.act("download")


if __name__ == "__main__":
    unittest.main()
