"""Rules shared by the editor, approval and export."""
import math
import re
import unicodedata

from media import CENTER, HEIGHTS, Problem, money

TOPICS = [
    ("Kích thích vị giác", "Nhìn gần một chút, bạn muốn thử miếng nào đầu tiên?", "Ghé Ốc 11 ăn cùng tụi mình nhé!"),
    ("Gây tò mò", "Nhìn hình đoán thử xem đây là món gì?", "Để lại đáp án của bạn bên dưới nhé!"),
    ("Rủ rê bạn bè", "Trong hội ai hay bảo “ăn ít thôi” rồi gọi thêm một đĩa?", "Rủ người ấy ghé Ốc 11 thôi!"),
    ("Theo thời tiết", "Trời mát thế này, bạn thích ngồi lai rai với ai?", "Hẹn nhau một bữa ở Ốc 11 nhé!"),
    ("Hậu trường chế biến", "Cùng ghé vào bếp Ốc 11 xem món này được làm ra sao nhé.", "Bạn muốn xem thêm món nào vào lần tới?"),
    ("Không khí tại quán", "Một góc nhỏ ở Ốc 11 dành cho những buổi ngồi chuyện trò.", "Hẹn gặp bạn và hội bạn ở quán!"),
]
DEFAULTS = dict(address="", hours="", phone="", logo=None,
                templates=[dict(name=name, lead=lead, invite=invite) for name, lead, invite in TOPICS])
CATEGORIES = ("Món ăn", "Không gian", "Bếp", "Khách tại quán", "Khác")
PRICE = re.compile(r"(?<!\w)\d+(?:[., ]\d+)*\s*(?:vnđ|vnd|đồng|đ|₫|k|nghìn|ngàn)(?!\w)|"
                   r"(?<!\d)\d{1,3}(?:[.,]\d{3})+(?!\d)", re.I)


def clean(value, limit, optional=False):
    if not isinstance(value, str):
        raise Problem("Vui lòng nhập văn bản.")
    value = unicodedata.normalize("NFC", value.strip())
    if (not optional and not value) or len(value) > limit:
        raise Problem(f"Vui lòng kiểm tra nội dung (tối đa {limit} ký tự).")
    return value


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Problem(f"Cần nhập số nguyên từ {low} đến {high}.")
    return value


def seconds(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise Problem("Thời gian cắt không hợp lệ.")
    return round(value, 2)


def read_layout(data, ids, is_video):
    ratio = data.get("ratio", "9:16" if is_video else "1:1")
    if ratio not in HEIGHTS:
        raise Problem("Tỷ lệ ảnh không hợp lệ.")
    crops = {}
    for asset in ids:
        crop = data.get("crops", {}).get(str(asset), CENTER)
        crops[str(asset)] = dict(x=integer(crop["x"], 0, 100), y=integer(crop["y"], 0, 100),
                                zoom=integer(crop["zoom"], 100, 300))
    return dict(topic=integer(data.get("topic", 0), 0, len(TOPICS)-1),
                lead=clean(data["lead"], 800, True), invite=clean(data["invite"], 800, True),
                mention=bool(data.get("mention")), text_price=bool(data.get("text_price")),
                title=bool(data.get("title")), image_price=bool(data.get("image_price")),
                ratio=ratio, crops=crops, mute=is_video and bool(data.get("mute")),
                subtitle=clean(data.get("subtitle", ""), 80, True).replace("\n", " ") if is_video else "",
                start=seconds(data.get("start", 0)) if is_video else 0,
                end=seconds(data.get("end", 0)) if is_video else 0,
                music=data.get("music") if is_video else None)


def footer(settings):
    return "\n".join(label + settings[key] for key, label in
                     [("address", ""), ("hours", "Mở cửa • "), ("phone", "Liên hệ • ")] if settings[key])


def uses_price(layout):
    return layout["text_price"] or layout["image_price"] or any(
        "{price}" in layout[k] for k in ("lead", "invite", "subtitle"))


def caption(facts, layout):
    line = facts["name"] if layout["mention"] else ""
    if layout["text_price"] and facts["price"] is not None:
        line = " · ".join(filter(None, (line, money(facts))))
    price = money(facts) if facts["price"] is not None else "[thiếu giá]"
    lead = layout["lead"].replace("{price}", price)
    invite = layout["invite"].replace("{price}", price)
    return "\n\n".join(filter(None, (lead, line, invite, facts["footer"])))


def issue(facts, layout):
    if any(a.get("reference") for a in facts["media"]):
        return "Ảnh mẫu chỉ dùng để tham chiếu. Hãy chọn lại ảnh đăng bài."

    if not facts["active"]:
        return "Món đã ngừng bán. Hãy chọn lại món và tư liệu."
    if not facts["rights"]:
        return "Tư liệu chưa có quyền sử dụng. Hãy chọn lại ảnh, video hoặc nhạc."
    if uses_price(layout) and facts["price"] is None:
        return "Hãy nhập giá trong thực đơn hoặc tắt giá và bỏ {price}."
    if not facts["item"] and (layout["mention"] or layout["title"]):
        return "Hãy chọn món hoặc tắt tên món."
    if any(PRICE.search(layout[key]) for key in ("lead", "invite", "subtitle")):
        return "Có giá nhập tay. Xóa giá hoặc dùng {price} để lấy giá từ thực đơn."
    if not any((layout["lead"], layout["invite"], layout["mention"], layout["text_price"])):
        return "Hãy thêm nội dung bài viết."
    return ""
