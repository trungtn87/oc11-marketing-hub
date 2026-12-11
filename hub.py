"""Local storage, rendering and the approval boundary for OC11."""
import base64
import io
import json
import sqlite3
import unicodedata
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

FONT = Path(__file__).parent / "fonts/DejaVuSans-Bold.ttf"
DRAFT, APPROVED, POSTED = "Nháp", "Đã duyệt", "Đã đăng"
DEFAULT = dict(lead="Hôm nay mời bạn ghé Ốc 11.", invite="Hẹn gặp bạn tại quán!",
               x=50, y=50, zoom=100, overlay=True)


class Problem(ValueError):
    pass


def clean(value, limit):
    if not isinstance(value, str):
        raise Problem("Vui lòng nhập văn bản.")
    value = unicodedata.normalize("NFC", value.strip())
    if not value or len(value) > limit:
        raise Problem(f"Vui lòng nhập từ 1 đến {limit} ký tự.")
    return value


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Problem(f"Cần nhập số nguyên từ {low} đến {high}.")
    return value


def money(facts):
    price = format(facts["price"], ",").replace(",", ".")
    return f"{price}đ/{facts['unit']}"


def caption(facts, layout):
    return "\n\n".join(filter(None, [layout["lead"], facts["name"] + " · " + money(facts), layout["invite"]]))


def render(root, facts, layout):
    with Image.open(root / facts["photo"]) as im:
        photo = ImageOps.exif_transpose(im).convert("RGB")
    w, h = photo.size
    side = max(1, min(w, h) * 100 // layout["zoom"])
    x = (w - side) * layout["x"] // 100
    y = (h - side) * layout["y"] // 100
    out = photo.crop((x, y, x + side, y + side)).resize((1080, 1080), Image.Resampling.LANCZOS)
    if facts["logo"]:
        with Image.open(root / facts["logo"]) as im:
            logo = ImageOps.exif_transpose(im).convert("RGBA")
        logo.thumbnail((210, 150), Image.Resampling.LANCZOS)
        out.paste(logo, (1044 - logo.width, 36), logo)
    if layout["overlay"]:
        draw = ImageDraw.Draw(out)
        draw.rectangle((0, 865, 1080, 1080), fill="#173732")
        for line, size, top in [(facts["name"], 62, 892), (money(facts), 46, 990)]:
            font = ImageFont.truetype(str(FONT), size)
            length = draw.textlength(line, font=font)
            if length > 992:
                font = ImageFont.truetype(str(FONT), max(1, int(size * 992 / length)))
            draw.text((44, top), line, fill="white", font=font, anchor="lt")
    buf = io.BytesIO()
    out.save(buf, format="JPEG", quality=94, subsampling=0)
    return buf.getvalue()


SCHEMA = """
CREATE TABLE IF NOT EXISTS menu_items(id INTEGER PRIMARY KEY,name TEXT,price INTEGER,unit TEXT,active INTEGER);
CREATE TABLE IF NOT EXISTS assets(id INTEGER PRIMARY KEY,item INTEGER REFERENCES menu_items(id),file TEXT,source TEXT,rights INTEGER);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY,item INTEGER REFERENCES menu_items(id),
 asset INTEGER REFERENCES assets(id),layout TEXT,state TEXT,rev INTEGER DEFAULT 1,reason TEXT DEFAULT '',
 facts TEXT,body TEXT,jpeg BLOB);
"""


class Hub:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "images").mkdir(exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)
        db.close()

    def connect(self):
        db = sqlite3.connect(self.root / "hub.sqlite3", timeout=20)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def store_file(self, encoded):
        try:
            raw = base64.b64decode(encoded, validate=True)
            with Image.open(io.BytesIO(raw)) as im:
                ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[im.format]
                if im.width * im.height > 32_000_000:
                    raise Problem("Ảnh vượt quá 32 megapixel.")
                im.load()
        except Problem:
            raise
        except (ValueError, OSError, KeyError, Image.DecompressionBombError) as exc:
            raise Problem("Hãy chọn ảnh JPEG, PNG hoặc WebP hợp lệ.") from exc
        name = f"images/{uuid.uuid4().hex}.{ext}"
        (self.root / name).write_bytes(raw)
        return name

    def run(self, action, data):
        db = self.connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            result = self.dispatch(db, action, data)
            db.commit()
            return result
        finally:
            db.close()

    def facts(self, db, item, asset):
        row = db.execute("""SELECT m.id AS item,m.name,m.price,m.unit,m.active,a.id AS asset,
                a.file AS photo,a.source,a.rights,(SELECT value FROM settings WHERE key='logo') AS logo
                FROM menu_items m JOIN assets a ON a.item=m.id WHERE m.id=? AND a.id=?""", (item, asset)).fetchone()
        if not row:
            raise Problem("Hãy chọn ảnh thuộc món.")
        return dict(row)

    @staticmethod
    def invalidate(db, where, args, reason):
        db.execute(f"""UPDATE posts SET state=?,rev=rev+1,reason=?,jpeg=NULL,body=NULL,facts=NULL
                    WHERE state!=? AND {where}""", (DRAFT, reason, POSTED, *args))

    def dispatch(self, db, action, d):
        if action == "library":
            return dict(items=[dict(r) for r in db.execute("SELECT * FROM menu_items ORDER BY id DESC")],
                        assets=[dict(r) for r in db.execute("SELECT * FROM assets ORDER BY id DESC")],
                        posts=[dict(r) for r in db.execute("""SELECT p.id,p.state,p.reason,
                            COALESCE(json_extract(p.facts,'$.name'),m.name) AS name FROM posts p
                            JOIN menu_items m ON p.item=m.id ORDER BY p.id DESC""")],
                        logo=next((r[0] for r in db.execute("SELECT value FROM settings WHERE key='logo'")), None))
        if action == "menu":
            name, unit = clean(d["name"], 80), clean(d["unit"], 24)
            if any(c in name + unit for c in "\n\r\t"):
                raise Problem("Tên món và đơn vị cần nằm trên một dòng.")
            values = (name, integer(d["price"], 0, 999999999999), unit, int(bool(d["active"])))
            if not d.get("id"):
                return db.execute("INSERT INTO menu_items(name,price,unit,active) VALUES(?,?,?,?)", values).lastrowid
            old = db.execute("SELECT name,price,unit,active FROM menu_items WHERE id=?", (d["id"],)).fetchone()
            if not old:
                raise Problem("Không tìm thấy món.")
            reasons = [msg for a, b, msg in zip(old, values, ["Tên món đã đổi.", "Giá đã đổi. Nếu đã hẹn bài, hãy sửa hoặc hủy lịch trong Meta Business Suite.", "Đơn vị bán đã đổi.", "Trạng thái bán đã đổi." ]) if a != b]
            if reasons:
                if not values[3]:
                    reasons.append("Món đã ngừng bán.")
                db.execute("UPDATE menu_items SET name=?,price=?,unit=?,active=? WHERE id=?", (*values, d["id"]))
                self.invalidate(db, "item=?", (d["id"],), " ".join(reasons))
            return d["id"]
        if action == "asset":
            source = clean(d["source"], 200)
            if not db.execute("SELECT 1 FROM menu_items WHERE id=?", (d["item"],)).fetchone():
                raise Problem("Hãy tạo món trước.")
            file = self.store_file(d["image"])
            return db.execute("INSERT INTO assets(item,file,source,rights) VALUES(?,?,?,?)",
                              (d["item"], file, source, int(bool(d["rights"])))).lastrowid
        if action == "rights":
            changed = db.execute("UPDATE assets SET rights=? WHERE id=? AND rights!=?", (d["rights"], d["id"], d["rights"])).rowcount
            if changed:
                self.invalidate(db, "asset=?", (d["id"],), "Quyền sử dụng ảnh đã thay đổi." if d["rights"] else "Đã thu hồi quyền sử dụng ảnh.")
            return True
        if action == "logo":
            path = self.store_file(d["image"])
            db.execute("INSERT OR REPLACE INTO settings VALUES('logo',?)", (path,))
            self.invalidate(db, "1=1", (), "Logo đã đổi.")
            return True
        if action == "create":
            facts = self.facts(db, d["item"], d["asset"])
            self.eligible(facts)
            return db.execute("INSERT INTO posts(item,asset,layout,state) VALUES(?,?,?,?)",
                              (d["item"], d["asset"], json.dumps(DEFAULT), DRAFT)).lastrowid
        post = db.execute("SELECT * FROM posts WHERE id=?", (d["id"],)).fetchone()
        if not post:
            raise Problem("Không tìm thấy bài.")
        facts = self.facts(db, post["item"], post["asset"])
        layout = json.loads(post["layout"])
        if action == "view":
            frozen = post["state"] != DRAFT
            jpg = post["jpeg"] if frozen else render(self.root, facts, layout)
            shown = json.loads(post["facts"]) if frozen else facts
            return dict(id=post["id"], state=post["state"], rev=post["rev"], layout=layout, facts=shown,
                        reason=post["reason"], body=post["body"] if frozen else caption(shown, layout),
                        jpeg=base64.b64encode(jpg).decode())
        if post["state"] == POSTED:
            raise Problem("Bản đã đăng được lưu cố định.")
        if d["rev"] != post["rev"]:
            raise Problem(post["reason"] or "Bài đã đổi. Vui lòng xem lại bản mới.")
        if action == "edit":
            new = {k: str(d[k]).strip() for k in ("lead", "invite")}
            if any(len(v) > 800 for v in new.values()):
                raise Problem("Mỗi đoạn tối đa 800 ký tự.")
            for k, lo, hi in [("x", 0, 100), ("y", 0, 100), ("zoom", 100, 300)]:
                new[k] = integer(d[k], lo, hi)
            new["overlay"] = bool(d["overlay"])
            if new != layout:
                self.invalidate(db, "id=?", (post["id"],), "Lời bài hoặc bố cục ảnh đã sửa. Hãy duyệt lại.")
                db.execute("UPDATE posts SET layout=? WHERE id=?", (json.dumps(new), post["id"]))
            return True
        self.eligible(facts)
        if action == "approve" and post["state"] == DRAFT:
            jpg = render(self.root, facts, layout)
            db.execute("UPDATE posts SET state=?,rev=rev+1,reason='',facts=?,body=?,jpeg=? WHERE id=?",
                       (APPROVED, json.dumps(facts, ensure_ascii=False), caption(facts, layout), jpg, post["id"]))
            return True
        # Both export actions and manual publication share this transaction and snapshot check.
        if post["state"] != APPROVED or json.loads(post["facts"]) != facts:
            raise Problem(post["reason"] or "Hãy duyệt bản cập nhật trước khi xuất.")
        if action == "copy":
            return post["body"]
        if action == "download":
            return base64.b64encode(post["jpeg"]).decode()
        if action == "publish" and d.get("confirmed") is True:
            db.execute("UPDATE posts SET state=?,rev=rev+1 WHERE id=?", (POSTED, post["id"]))
            return True
        raise Problem("Thao tác không hợp lệ.")

    @staticmethod
    def eligible(facts):
        if not facts["active"]:
            raise Problem("Món đã ngừng bán.")
        if not facts["rights"]:
            raise Problem("Ảnh chưa có quyền sử dụng.")
        if not facts["logo"]:
            raise Problem("Hãy lưu logo quán trước khi tạo bài.")
