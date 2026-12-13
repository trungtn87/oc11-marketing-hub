"""Local data and approval rules for OC11."""
import base64
import json
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

import profiles
from content import (CATEGORIES, DEFAULTS, caption, clean, footer, integer, issue,
                     read_layout, uses_price)
from media import Problem, browser_copy, graphics, money, render_photo, render_video, store_photo

DRAFT, APPROVED, POSTED = "Nháp", "Đã duyệt", "Đã đăng"
SCHEMA = """
CREATE TABLE IF NOT EXISTS menu_items(id INTEGER PRIMARY KEY,name TEXT,price INTEGER,unit TEXT,active INTEGER);
CREATE TABLE IF NOT EXISTS assets(id INTEGER PRIMARY KEY,item INTEGER REFERENCES menu_items(id),file TEXT,source TEXT,rights INTEGER);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY,item INTEGER REFERENCES menu_items(id),
 asset INTEGER REFERENCES assets(id),layout TEXT,state TEXT,rev INTEGER DEFAULT 1,reason TEXT DEFAULT '',
 facts TEXT,body TEXT,jpeg BLOB);
"""


def encode(data):
    return json.dumps(data, ensure_ascii=False)


def config(db):
    values = dict(db.execute("SELECT key,value FROM settings"))
    if "templates" in values:
        values["templates"] = json.loads(values["templates"])
    values["brand"] = json.loads(values.get("brand", '{"name":"Ốc 11"}'))
    values["revision"] = int(values.get("revision", 0))
    return DEFAULTS | values


def migrate(db):
    # Keep legacy JPEGs and text verbatim, even for posts with retired sources.
    additions = {
        "menu_items": {"rev": "INTEGER DEFAULT 1", "profile": "TEXT NOT NULL DEFAULT '{}'"},
        "assets": {"reference": "INTEGER NOT NULL DEFAULT 0", "kind": "TEXT DEFAULT 'photo'", "category": "TEXT DEFAULT 'Món ăn'",
                   "duration": "REAL DEFAULT 0", "has_audio": "INTEGER DEFAULT 0"},
        "posts": {"asset_ids": "TEXT", "outputs": "TEXT DEFAULT '[]'"},
    }
    for table, columns in additions.items():
        existing = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
        for name, definition in columns.items():
            if name not in existing:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
    for row in db.execute("SELECT id,asset,layout,state FROM posts WHERE asset_ids IS NULL").fetchall():
        old = json.loads(row["layout"])
        ids = [row["asset"]]
        layout = read_layout(dict(lead=old["lead"], invite=old["invite"], mention=True,
                                  text_price=True, title=old["overlay"], image_price=old["overlay"],
                                  crops={str(ids[0]): old}), ids, False)
        db.execute("UPDATE posts SET layout=?,asset_ids=? WHERE id=?",
                   (encode(layout), encode(ids), row["id"]))


def source_data(db, item, ids, music=None):
    if not isinstance(ids, list) or not ids or any(type(i) is not int for i in ids) or len(ids) != len(set(ids)):
        raise Problem("Chọn ít nhất một ảnh hoặc một video, mỗi tệp một lần.")
    menu = dict(item=None, name="", price=None, unit="", active=True)
    if item is not None:
        row = db.execute("SELECT id AS item,name,price,unit,active FROM menu_items WHERE id=?", (item,)).fetchone()
        if not row:
            raise Problem("Không tìm thấy món.")
        menu = dict(row)
    selected = []
    for key in ids + ([music] if music else []):
        row = db.execute("SELECT * FROM assets WHERE id=?", (key,)).fetchone()
        if not row:
            raise Problem("Không tìm thấy tư liệu.")
        media = dict(row)
        # Old approvals contain the original asset fields. Keep those snapshots comparable.
        if not media["reference"]:
            del media["reference"]
        selected.append(media)
    track = selected.pop() if music else None
    if track and track["kind"] != "audio":
        raise Problem("Chọn đúng tệp nhạc nền.")
    video = selected[0]["kind"] == "video"
    if (video and len(ids) != 1) or (not video and (music or any(a["kind"] != "photo" for a in selected))):
        raise Problem("Mỗi bài dùng một video hoặc một nhóm ảnh.")
    if item and any(a["item"] not in (item, None) for a in selected):
        raise Problem("Chọn tư liệu đúng món hoặc bỏ liên kết món.")
    settings = config(db)
    return dict(**menu, media=selected, music=track, video=video, logo=settings["logo"],
                rights=all(a["rights"] for a in selected) and (not track or bool(track["rights"])),
                footer=footer(settings))


def public_facts(facts, layout):
    result = facts.copy()
    if not uses_price(layout):
        result["price"] = None
        result["unit"] = ""
    return result


def matches(snapshot, facts, layout):
    if "media" in snapshot:
        return snapshot == public_facts(facts, layout)
    # Original releases stored one asset directly in the snapshot.
    asset = facts["media"][0]
    original = dict(facts, asset=asset["id"], photo=asset["file"], source=asset["source"])
    return not facts["footer"] and all(original.get(k) == v for k, v in snapshot.items())


def post_row(db, key):
    row = db.execute("SELECT * FROM posts WHERE id=?", (key,)).fetchone()
    if not row:
        raise Problem("Không tìm thấy bài.")
    return row


def check_revision(post, data):
    if data.get("rev") != post["rev"]:
        raise Problem(post["reason"] or "Bài đã đổi. Vui lòng xem lại bản mới.")


def reset(db, key, reason):
    db.execute("""UPDATE posts SET state=?,rev=rev+1,reason=?,jpeg=NULL,body=NULL,facts=NULL,outputs='[]'
                  WHERE id=? AND state!=?""", (DRAFT, reason, key, POSTED))


def invalidate(db, reason, *, item=None, asset=None, price_only=False):
    for row in db.execute("SELECT id,item,asset_ids,layout FROM posts WHERE state!=?", (POSTED,)).fetchall():
        layout = json.loads(row["layout"])
        if item and row["item"] != item:
            continue
        if asset and asset not in json.loads(row["asset_ids"]) and layout["music"] != asset:
            continue
        if price_only and not uses_price(layout):
            continue
        reset(db, row["id"], reason)


def save_menu(db, data):
    name, unit = clean(data["name"], 80), clean(data["unit"], 24)
    if any(c in name + unit for c in "\n\r\t"):
        raise Problem("Tên món và đơn vị cần nằm trên một dòng.")
    price = data.get("price")
    if price is not None:
        integer(price, 0, 999999999999)
    values = (name, price, unit, int(bool(data["active"])))
    if not data.get("id"):
        profile = profiles.fields(data.get("profile", {}), profiles.DISH)
        return db.execute("INSERT INTO menu_items(name,price,unit,active,profile) VALUES(?,?,?,?,?)",
                          (*values, encode(profile))).lastrowid
    old = db.execute("SELECT name,price,unit,active,rev,profile FROM menu_items WHERE id=?", (data["id"],)).fetchone()
    if not old or old["rev"] != data.get("rev"):
        raise Problem("Món đã được sửa ở cửa sổ khác. Đóng và tải lại thực đơn trước khi sửa.")
    changed = {key for key, a, b in zip(old.keys(), old, values) if a != b}
    previous = json.loads(old["profile"])
    profile = profiles.fields(data.get("profile", previous), profiles.DISH)
    if changed or profile != previous:
        db.execute("UPDATE menu_items SET name=?,price=?,unit=?,active=?,profile=?,rev=rev+1 WHERE id=?",
                   (*values, encode(profile), data["id"]))
    if changed:
        messages = {"name": "Tên món đã đổi.", "price": "Giá đã đổi.", "unit": "Đơn vị bán đã đổi.",
                    "active": "Món đã bán lại." if values[3] else "Món đã ngừng bán."}
        reason = " ".join(msg for key, msg in messages.items() if key in changed)
        invalidate(db, reason, item=data["id"], price_only=changed <= {"price", "unit"})
    return data["id"]


def save_settings(db, data, root):
    before = config(db)
    if data.get("revision", 0) != before["revision"]:
        raise Problem("Cài đặt vừa thay đổi. Mở lại Cài đặt trước khi lưu.")
    brand = profiles.fields(data.get("brand", before["brand"]), profiles.BRAND)
    values = {key: clean(data[key], 200, True) for key in ("address", "phone", "hours")}
    if len(data["templates"]) != len(DEFAULTS["templates"]):
        raise Problem("Cần đủ sáu mẫu.")
    templates = [dict(name=t["name"], lead=clean(d["lead"], 800, True), invite=clean(d["invite"], 800, True))
                 for t, d in zip(DEFAULTS["templates"], data["templates"])]
    db.executemany("INSERT OR REPLACE INTO settings VALUES(?,?)",
                   list(values.items()) + [("templates", encode(templates)), ("brand", encode(brand)),
                                           ("revision", str(before["revision"] + 1))])
    if "image" in data:
        logo = store_photo(root, base64.b64decode(data["image"], validate=True)) if data["image"] else None
        db.execute("INSERT OR REPLACE INTO settings VALUES('logo',?)", (logo,))
        invalidate(db, "Logo đã đổi.")
    if footer(before) != footer(values):
        invalidate(db, "Chân bài đã đổi.")
    return True


def save_post(db, item, ids, layout, key=None):
    values = (item, ids[0], encode(ids), encode(layout))
    if key is None:
        return db.execute("INSERT INTO posts(item,asset,asset_ids,layout,state) VALUES(?,?,?,?,?)",
                          (*values, DRAFT)).lastrowid
    old = post_row(db, key)
    prior = json.loads(old["layout"])
    visual_keys = ("title", "image_price", "ratio", "crops", "start", "end", "subtitle", "music", "mute")
    reusable = (old["item"] == item and json.loads(old["asset_ids"]) == ids and
                all(layout[k] == prior[k] for k in visual_keys))
    reason = "Nội dung hoặc tư liệu đã sửa. Hãy duyệt lại." if old["state"] == APPROVED else ""
    reset(db, key, reason)
    if reusable:
        db.execute("UPDATE posts SET outputs=? WHERE id=?", (old["outputs"], key))
    db.execute("UPDATE posts SET item=?,asset=?,asset_ids=?,layout=? WHERE id=?", (*values, key))
    return key


class Hub:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        for name in ("images", "renders"):
            (self.root / name).mkdir(exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            migrate(db)
        self.sync_profiles()

    def sync_profiles(self):
        try:
            with closing(self.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                profiles.sync(db, self.root, config(db))
            self.profile_error = ""
        except (OSError, sqlite3.Error, Problem) as exc:
            self.profile_error = f"Chưa đồng bộ được thư mục hồ sơ. {exc}"

    def export_profiles(self, stream):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            profiles.export(db, self.root, config(db), stream)

    def connect(self):
        db = sqlite3.connect(self.root / "hub.sqlite3", timeout=20)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def browser_copy(self, data):
        with closing(self.connect()) as db:
            row = post_row(db, data["id"])
            check_revision(row, data)
            files = json.loads(row["outputs"])
        if len(files) != 1 or not files[0].endswith(".mp4"):
            raise Problem("Cần dựng video trước.")
        source = self.root / files[0]
        target = source.with_suffix(".webm")
        if not target.exists():
            temp = target.with_name(uuid.uuid4().hex + ".webm")
            try:
                browser_copy(source, temp)
                with closing(self.connect()) as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    check_revision(post_row(db, data["id"]), data)
                    temp.replace(target)
            finally:
                temp.unlink(missing_ok=True)
        return "/renders/" + target.name

    def run(self, action, data):
        if action == "sync":
            self.sync_profiles()
            if self.profile_error:
                raise Problem(self.profile_error)
            return True
        if action == "preview":
            return self.preview(data)
        if action == "browsercopy":
            return self.browser_copy(data)
        # Remove obsolete renders only after the SQLite transaction has committed.
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if action in {"menu", "rights", "logo", "settings", "edit", "classify"}:
                previous = {r["id"]: r["outputs"] for r in db.execute(
                    "SELECT id,outputs FROM posts WHERE state!=? AND outputs!='[]'", (POSTED,))}
            else:
                previous = {}
            result = self.dispatch(db, action, data)
            discarded = []
            if previous:
                for row in db.execute("SELECT id FROM posts WHERE outputs='[]'"):
                    if row["id"] in previous:
                        discarded.extend(json.loads(previous[row["id"]]))
        for name in discarded:
            path = self.root / name
            try:
                path.unlink(missing_ok=True)
                if path.suffix == ".mp4":
                    path.with_suffix(".webm").unlink(missing_ok=True)
            except OSError:
                pass  # A player may still have this file open on Windows.
        if action in profiles.PROFILE_ACTIONS:
            self.sync_profiles()
        return result

    def dispatch(self, db, action, d):
        if action == "library":
            return dict(items=[dict(r, profile=json.loads(r["profile"])) for r in
                               db.execute("SELECT * FROM menu_items ORDER BY id DESC")],
                        brand_fields=profiles.BRAND, dish_fields=profiles.DISH,
                        profile_path=str(self.root.resolve() / profiles.FOLDER), profile_error=self.profile_error,
                        assets=[dict(r) for r in db.execute("SELECT * FROM assets ORDER BY id DESC")],
                        posts=[dict(r) for r in db.execute("""SELECT p.id,p.state,p.reason,
                            COALESCE(json_extract(p.facts,'$.name'),m.name,'') AS name,
                            json_extract(p.layout,'$.topic') AS topic, p.asset, a.kind,
                            json_array_length(p.asset_ids) AS count
                            FROM posts p LEFT JOIN menu_items m ON p.item=m.id
                            JOIN assets a ON p.asset=a.id ORDER BY p.id DESC""")],
                        settings=config(db), categories=CATEGORIES)
        if action == "menu":
            return save_menu(db, d)
        if action == "settings":
            return save_settings(db, d, self.root)
        if action == "asset":
            source = clean(d["source"], 200)
            if d.get("item") and not db.execute("SELECT 1 FROM menu_items WHERE id=?", (d["item"],)).fetchone():
                raise Problem("Không tìm thấy món.")
            category = d.get("category", CATEGORIES[0])
            if category not in CATEGORIES:
                raise Problem("Nhóm tư liệu không hợp lệ.")
            reference = bool(d.get("reference"))
            if reference and (d.get("kind", "photo") != "photo" or not d.get("item")):
                raise Problem("Ảnh mẫu cần là ảnh tĩnh và phải gắn với một món.")
            if "file" in d:
                path = d["file"]
            else:
                path = store_photo(self.root, base64.b64decode(d["image"], validate=True))
            return db.execute("""INSERT INTO assets(item,file,source,rights,category,kind,duration,has_audio,reference)
                                 VALUES(?,?,?,?,?,?,?,?,?)""",
                              (d.get("item"), path, source, bool(d["rights"]), category,
                               d.get("kind", "photo"), d.get("duration", 0), d.get("has_audio", False), reference)).lastrowid
        if action == "classify":
            row = db.execute("SELECT * FROM assets WHERE id=?", (d["id"],)).fetchone()
            if not row or row["kind"] != "photo":
                raise Problem("Chỉ dùng ảnh tĩnh làm mẫu.")
            item = d.get("item")
            if d["reference"] and not item:
                raise Problem("Hãy chọn món cho ảnh mẫu.")
            if d.get("previous") is not None and d["previous"] != [row["item"], row["reference"]]:
                raise Problem("Ảnh vừa được phân loại lại. Hãy mở lại Kho tư liệu.")
            if item and not db.execute("SELECT 1 FROM menu_items WHERE id=?", (item,)).fetchone():
                raise Problem("Món không tồn tại.")
            if item != row["item"] and item and db.execute(
                """SELECT 1 FROM posts p, json_each(p.asset_ids) a
                   WHERE a.value=? AND p.item!=? AND p.state!=?""", (row["id"], item, POSTED)
            ).fetchone():
                raise Problem("Bài chưa đăng đang dùng ảnh cho món khác. Hãy đổi ảnh ở bài đó trước.")
            if (item, bool(d["reference"])) != (row["item"], row["reference"]):
                db.execute("UPDATE assets SET reference=?,item=? WHERE id=?", (bool(d["reference"]), item, row["id"]))
                invalidate(db, "Món hoặc mục đích sử dụng ảnh đã đổi.", asset=row["id"])
            return True
        if action == "rights":
            changed = db.execute("UPDATE assets SET rights=? WHERE id=? AND rights!=?",
                                 (d["rights"], d["id"], d["rights"])).rowcount
            if changed:
                invalidate(db, "Quyền sử dụng tư liệu đã thay đổi.", asset=d["id"])
            return True
        if action == "logo":
            path = store_photo(self.root, base64.b64decode(d["image"], validate=True)) if d["image"] else None
            db.execute("INSERT OR REPLACE INTO settings VALUES('logo',?)", (path,))
            invalidate(db, "Logo đã đổi.")
            return True
        if action == "create":
            item, ids = d.get("item"), d["ids"]
            facts = source_data(db, item, ids)
            if any(a.get("reference") for a in facts["media"]):
                raise Problem("Ảnh mẫu chỉ dùng để tham chiếu.")
            if not facts["active"] or not facts["rights"]:
                raise Problem("Chọn món còn bán và tư liệu đã xác nhận quyền dùng.")
            topic = integer(d.get("topic", 0), 0, 5)
            template = config(db)["templates"][topic]
            layout = read_layout(dict(template, topic=topic, mention=bool(item) and topic != 1), ids, facts["video"])
            return save_post(db, item, ids, layout)

        post = post_row(db, d["id"])
        ids, layout = json.loads(post["asset_ids"]), json.loads(post["layout"])
        if action == "view":
            if post["state"] != POSTED and any(not (self.root / f).is_file() for f in json.loads(post["outputs"])):
                reset(db, post["id"], "Thiếu tệp đã dựng. Hãy kiểm tra lại bản xem trước.")
                post = post_row(db, post["id"])
            return self.view(post, ids, layout, db)
        check_revision(post, d)
        if action == "duplicate" and post["state"] == POSTED:
            key = save_post(db, post["item"], ids, layout)
            facts = source_data(db, post["item"], ids, layout["music"])
            db.execute("UPDATE posts SET reason=? WHERE id=?", (issue(facts, layout), key))
            return key
        if post["state"] == POSTED:
            raise Problem("Bản đã đăng được lưu cố định.")
        if action == "edit":
            item, new_ids = d["item"], d["ids"]
            facts = source_data(db, item, new_ids, d["layout"].get("music"))
            if new_ids != ids and any(a.get("reference") for a in facts["media"]):
                raise Problem("Ảnh mẫu chỉ dùng để tham chiếu.")
            new = read_layout(d["layout"], new_ids, facts["video"])
            if (item, new_ids, new) != (post["item"], ids, layout):
                save_post(db, item, new_ids, new, post["id"])
            return True
        facts = source_data(db, post["item"], ids, layout["music"])
        problem = issue(facts, layout)
        if problem:
            raise Problem(problem)
        files = json.loads(post["outputs"])
        if not post["jpeg"] and (len(files) != len(ids) or not all((self.root / f).is_file() for f in files)):
            raise Problem("Hãy tạo lại bản xem trước.")
        if action == "approve" and post["state"] == DRAFT:
            db.execute("UPDATE posts SET state=?,rev=rev+1,reason='',facts=?,body=? WHERE id=?",
                       (APPROVED, encode(public_facts(facts, layout)), caption(facts, layout), post["id"]))
            return True
        if post["state"] != APPROVED or not matches(json.loads(post["facts"]), facts, layout):
            raise Problem(post["reason"] or "Hãy duyệt bản cập nhật trước khi xuất.")
        if action == "copy":
            return post["body"]
        if action == "download":
            return dict(files=files, legacy=post["jpeg"])
        if action == "publish" and d.get("confirmed") is True:
            db.execute("UPDATE posts SET state=?,rev=rev+1 WHERE id=?", (POSTED, post["id"]))
            return True
        raise Problem("Thao tác không hợp lệ.")

    def view(self, post, ids, layout, db):
        frozen = post["state"] != DRAFT
        facts = json.loads(post["facts"]) if frozen else source_data(db, post["item"], ids, layout["music"])
        files = json.loads(post["outputs"])
        urls = ["/" + path for path in files]
        if post["jpeg"]:
            urls = ["data:image/jpeg;base64," + base64.b64encode(post["jpeg"]).decode()]
        return dict(id=post["id"], state=post["state"], rev=post["rev"], layout=layout,
                    item=post["item"], ids=ids, name=facts["name"], video=facts.get("video", False),
                    reason=post["reason"], problem="" if frozen else issue(facts, layout),
                    body=post["body"] if frozen else caption(facts, layout), urls=urls)

    def preview(self, data):
        # Render outside the write transaction. A changed revision discards the entire render.
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            post = post_row(db, data["id"])
            check_revision(post, data)
            if post["state"] != DRAFT or json.loads(post["outputs"]):
                raise Problem("Bản xem trước đã có. Mở lại bài để cập nhật.")
            ids, layout = json.loads(post["asset_ids"]), json.loads(post["layout"])
            facts = source_data(db, post["item"], ids, layout["music"])
            problem = issue(facts, layout)
            if problem:
                raise Problem(problem)
        if "{price}" in layout["subtitle"]:
            layout["subtitle"] = layout["subtitle"].replace("{price}", money(facts))
        layer = graphics(self.root, facts, layout)
        paths = []
        try:
            for asset in facts["media"]:
                extension = "mp4" if facts["video"] else "jpg"
                path = f"renders/{uuid.uuid4().hex}.{extension}"
                paths.append(path)
                if facts["video"]:
                    render_video(self.root, asset, facts["music"], layer, layout, self.root / path)
                else:
                    render_photo(self.root, asset["file"], layer, layout["crops"][str(asset["id"])], self.root / path)
            with closing(self.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                current = post_row(db, post["id"])
                check_revision(current, data)
                if current["outputs"] != post["outputs"]:
                    raise Problem("Bản xem trước đã đổi. Hãy mở lại bài.")
                db.execute("UPDATE posts SET outputs=? WHERE id=?", (encode(paths), post["id"]))
                result = self.view(post_row(db, post["id"]), ids, json.loads(post["layout"]), db)
            return result
        except Exception:
            for path in paths:
                (self.root / path).unlink(missing_ok=True)
            raise
