"""Owner-entered brand and dish profiles, projected from SQLite onto local files."""
import json
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from content import clean
from media import Problem

BRAND = {
    "name": "Tên quán", "audience": "Khách hàng chính", "service": "Phong cách phục vụ",
    "specialty": "Điểm đặc trưng", "services": "Dịch vụ thực tế",
    "page": "Fanpage", "maps": "Google Maps", "voice": "Giọng văn",
    "prefer": "Nên viết", "avoid": "Cần tránh",
}
DISH = {
    "group": "Nhóm món", "ingredients": "Nguyên liệu", "flavor": "Hương vị",
    "method": "Cách chế biến", "traits": "Đặc điểm nhận biết", "ideas": "Gợi ý nội dung",
}
CONTACT = {"address": "Địa chỉ", "hours": "Giờ mở cửa", "phone": "Điện thoại"}
CATEGORIES = {
    "Món ăn": "02_MonAn", "Không gian": "03_KhongGianQuan", "Bếp": "04_HauTruong",
    "Khách tại quán": "05_KhachHang", "Khác": "06_TaiNguyen",
}
BASE_RULES = ("Ưu tiên hình ảnh thật, gợi vị và tạo tò mò. Mặc định ẩn giá. "
              "Chỉ dùng dữ kiện đã có, bỏ qua mục trống. Không tự thêm ưu đãi, nguyên liệu hoặc dịch vụ.")
FOLDER = "HoSo"
PROFILE_ACTIONS = {"settings", "logo", "menu", "asset", "classify", "rights", "publish"}


def fields(data, labels):
    if not isinstance(data, dict):
        raise Problem("Hồ sơ không hợp lệ.")
    return {key: clean(data.get(key, ""), 200 if key in ("name", "group") else 1500, True)
            for key in labels}


def details(data, labels):
    return "\n\n".join(f"## {label}\n\n{data[key]}" for key, label in labels.items() if data.get(key))


def documents(settings, dishes, assets):
    """Files suitable for a portable profile. Internal prices and post media stay out."""
    brand = settings["brand"]
    root = "01_ThuongHieu"
    yield f"{root}/thong_tin_quan.md", "# Thông tin quán\n\n" + details(
        brand | settings, CONTACT | {k: v for k, v in BRAND.items() if k not in ("voice", "prefer", "avoid")})
    yield f"{root}/phong_cach_thuong_hieu.md", "# Giọng văn\n\n" + brand.get("voice", "")
    yield f"{root}/quy_tac_viet_bai.md", "# Quy tắc viết bài\n\n" + BASE_RULES + "\n\n" + details(
        brand, {"prefer": BRAND["prefer"], "avoid": BRAND["avoid"]})
    if settings["logo"]:
        logo = Path(settings["logo"])
        yield f"{root}/logo{logo.suffix}", logo

    refs = {}
    for asset in assets:
        if asset["reference"] and asset["rights"]:
            refs.setdefault(asset["item"], []).append(asset)
    index = []
    for dish in dishes:
        folder = f"Mon-{dish['id']:04d}"
        state = "Còn bán" if dish["active"] else "Ngừng bán"
        index.append(f"- [{dish['name']}]({folder}/thong_tin.md) · {state}")
        body = [f"# {dish['name']}", state, details(dish["profile"], DISH)]
        for asset in refs.get(dish["id"], []):
            source = Path(asset["file"])
            relative = f"anh_mau/{asset['id']}{source.suffix}"
            body.append(f"[Ảnh mẫu {asset['id']}]({relative}) · {asset['source']}")
            yield f"02_MonAn/{folder}/{relative}", source
        yield f"02_MonAn/{folder}/thong_tin.md", "\n\n".join(filter(None, body))
    yield "02_MonAn/danh_sach.md", "# Thực đơn\n\n" + "\n".join(index)
    yield "07_NoiDungMau/mau_bai_viet.md", "\n\n".join(
        f"## {t['name']}\n\n{t['lead']}\n\n{t['invite']}" for t in settings["templates"])


def local_indexes(db, dishes, assets):
    # Index the existing originals instead of duplicating large videos and albums.
    folders = {folder: [] for folder in CATEGORIES.values()}
    for dish in dishes:
        base = f"02_MonAn/Mon-{dish['id']:04d}"
        folders[base + "/anh_thuc_te"] = []
        folders[base + "/video"] = []
        folders[base + "/anh_mau"] = []
    for asset in assets:
        if not asset["rights"] or asset["reference"]:
            continue
        if asset["kind"] == "audio":
            folder = "06_TaiNguyen/NhacNen"
        elif asset["item"]:
            kind = "video" if asset["kind"] == "video" else "anh_thuc_te"
            folder = f"02_MonAn/Mon-{asset['item']:04d}/{kind}"
        else:
            folder = CATEGORIES[asset["category"]]
        path = "../" * (1 + len(Path(folder).parts)) + asset["file"]
        folders.setdefault(folder, []).append(f"- [Tệp {asset['id']}]({path}) · {asset['source']}")
    for folder, rows in folders.items():
        yield f"{folder}/tu_lieu.md", "# Tư liệu\n\n" + "\n".join(rows)
    posts = db.execute("SELECT id,body,outputs FROM posts WHERE state='Đã đăng' ORDER BY id DESC")
    for post in posts:
        links = [f"[Tệp {n}](../../{path})" for n, path in enumerate(json.loads(post["outputs"]), 1)]
        yield f"08_XuatBan/Bai-{post['id']}.md", "\n\n".join([post["body"], *links])


def read_data(db):
    dishes = [dict(row, profile=json.loads(row["profile"])) for row in db.execute("SELECT * FROM menu_items ORDER BY id")]
    assets = [dict(row) for row in db.execute("SELECT * FROM assets ORDER BY id")]
    return dishes, assets


def material(root, path):
    if not re.fullmatch(r"images/[0-9a-f]{32}\.(?:png|jpg|webp)", path.as_posix()):
        raise Problem("Đường dẫn tư liệu không hợp lệ.")
    return root / path


def write_file(target, source):
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(source, str):
        source = source.rstrip() + "\n"
        if target.is_file() and target.read_bytes() == source.encode():
            return
    elif target.is_file():
        current, original = target.stat(), source.stat()
        if (current.st_size, current.st_mtime_ns) == (original.st_size, original.st_mtime_ns):
            return
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        if isinstance(source, str):
            temporary.write_bytes(source.encode())
        else:
            shutil.copy2(source, temporary)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def sync(db, root, settings):
    folder = root / FOLDER
    dishes, assets = read_data(db)
    files = dict(documents(settings, dishes, assets))
    files.update(local_indexes(db, dishes, assets))
    (folder / "08_XuatBan").mkdir(parents=True, exist_ok=True)
    # A folder may already contain the owner's own photos. Only retire our previous copies.
    manifest = folder / ".oc11-copies.json"
    try:
        saved = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else []
    except ValueError:
        saved = []
    previous = {name for name in saved if isinstance(name, str)} if isinstance(saved, list) else set()
    copies = {name for name, source in files.items() if isinstance(source, Path)}
    for name in previous - copies:
        if re.fullmatch(r"(01_ThuongHieu/logo|02_MonAn/Mon-\d+/anh_mau/\d+)\.(jpg|png|webp)", name):
            (folder / name).unlink(missing_ok=True)
    write_file(manifest, json.dumps(sorted(copies)))
    for relative, source in files.items():
        write_file(folder / relative, material(root, source) if isinstance(source, Path) else source)


def export(db, root, settings, stream):
    dishes, assets = read_data(db)
    with zipfile.ZipFile(stream, "w") as archive:
        for name, source in documents(settings, [d for d in dishes if d["active"]], assets):
            if isinstance(source, Path):
                archive.write(material(root, source), name)
            else:
                archive.writestr(name, source.rstrip() + "\n")
