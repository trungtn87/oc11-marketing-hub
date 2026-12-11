"""Optional acceptance check. Uses installed Chromium (or Playwright's Chromium)."""
import base64
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw
from playwright.sync_api import expect, sync_playwright

REPO = Path(__file__).resolve().parents[1]


def start(root):
    proc = subprocess.Popen([sys.executable, str(REPO/"app.py"), "--data", str(root), "--no-browser"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return proc, proc.stdout.readline().strip().split()[-1]


def test_flow(tmp):
    root = tmp/"data"
    photo, logo = tmp/"photo.png", tmp/"logo.png"
    im = Image.new("RGB",(640,440),"#b7844e")
    ImageDraw.Draw(im).ellipse((190,65,490,365), fill="#faf1cf")
    im.save(photo)
    original = photo.read_bytes()
    Image.new("RGB",(110,75),"red").save(logo)
    proc,url = start(root)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),
                                         args=["--disable-background-networking","--no-sandbox"])
            ctx = browser.new_context(permissions=["clipboard-read","clipboard-write"])
            outside=[]
            def route(request):
                if urlsplit(request.request.url).hostname == "127.0.0.1":
                    request.continue_()
                else:
                    outside.append(request.request.url)
                    request.abort()
            ctx.route("**/*",route)
            page = ctx.new_page()
            other = ctx.new_page()
            def button(label, tab=page):
                return tab.get_by_role("button",name=label,exact=True)
            page.goto(url)
            button("Thực đơn").click()
            button("Thêm món").click()
            page.get_by_label("Tên món").fill("Ốc hương xào bơ tỏi")
            page.get_by_label("Giá (VND)").fill("85000")
            button("Lưu món").click()
            button("Thư viện ảnh").click()
            button("Lưu logo").click()
            page.get_by_label("Tệp ảnh").set_input_files(logo)
            page.get_by_role("dialog").get_by_role("button",name="Lưu logo").click()
            for source,allowed in [("Ảnh tự chụp",True),("Chờ quyền",False)]:
                button("Nhập ảnh món").click()
                page.get_by_label("Tệp ảnh").set_input_files(photo)
                page.get_by_label("Nguồn ảnh").fill(source)
                if allowed:
                    page.get_by_role("checkbox").check()
                button("Lưu ảnh").click()
            button("Bài viết").click()
            button("Soạn bài").click()
            expect(page.locator("select[name=asset] option")).to_have_count(1)
            expect(page.locator("select[name=asset]")).to_contain_text("Ảnh tự chụp")
            button("Tạo nháp").click()
            other.goto(url)
            button("Thực đơn",other).click()
            def price(value):
                button("Sửa món",other).click()
                other.get_by_label("Giá (VND)").fill(str(value))
                button("Lưu món",other).click()
                expect(other.get_by_role("dialog")).not_to_be_visible()
            for export in ["Sao chép nội dung","Tải ảnh"]:
                if export=="Tải ảnh":
                    price(85000)
                    button("← Bài viết").click()
                    button("Mở bài").click()
                button("Duyệt bài").click()
                expect(page.locator("#state")).to_have_text("Đã duyệt")
                price(90000)
                expect(page.locator("#body")).to_contain_text("85.000đ/phần")
                with page.expect_response(lambda r: r.url.endswith("/api/"+("copy" if export=="Sao chép nội dung" else "download"))) as result:
                    button(export).click()
                assert result.value.status==409
                expect(page.locator("#reason")).to_contain_text("Giá đã đổi")
                expect(page.locator("#body")).to_contain_text("90.000đ/phần")
                expect(page.locator("#state")).to_have_text("Nháp")
            button("Duyệt bài").click()
            page.bring_to_front()
            button("Sao chép nội dung").click()
            expect(page.locator("#notice")).to_have_text("Đã sao chép nội dung.")
            assert "90.000đ/phần" in page.evaluate("navigator.clipboard.readText()")
            with page.expect_download() as download:
                button("Tải ảnh").click()
            jpeg=Path(download.value.path()).read_bytes()
            preview=page.locator("#preview").get_attribute("src")
            assert jpeg==base64.b64decode(preview.split(",")[1])
            expect(page.locator("#state")).to_have_text("Đã duyệt")
            page.get_by_label("Lời dẫn").fill("Mời bạn ghé quán.")
            button("Duyệt bài").click()
            expect(page.locator("#state")).to_have_text("Đã duyệt")
            page.get_by_text("Chỉnh vùng cắt và chữ trên ảnh").click()
            page.get_by_label("Vị trí ngang").press("ArrowRight")
            button("Duyệt bài").click()
            expect(page.locator("#state")).to_have_text("Đã duyệt")
            page.once("dialog",lambda d:d.accept())
            button("Xác nhận đã đăng").click()
            expect(page.locator("#state")).to_have_text("Đã đăng")
            archived=page.locator("#preview").get_attribute("src")
            price(95000)
            proc.terminate()
            proc.wait(10)
            proc,url=start(root)
            page.goto(url)
            button("Mở bài").click()
            expect(page.locator("#state")).to_have_text("Đã đăng")
            expect(page.locator("#body")).to_contain_text("90.000đ/phần")
            assert page.locator("#preview").get_attribute("src")==archived
            assert original==photo.read_bytes()
            assert not outside,outside
            browser.close()
    finally:
        proc.terminate()
        proc.wait(10)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test_flow(Path(tmp))
    print("PASS Chromium: local-only two-window workflow, clipboard, JPEG, archive, application restart.")
