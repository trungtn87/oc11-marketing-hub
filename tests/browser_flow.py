"""Optional acceptance check. Uses installed Chromium (or Playwright's Chromium)."""
import zipfile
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
            page.set_default_timeout(6000)
            other.set_default_timeout(6000)
            page.goto(url)
            button("Thực đơn").click()
            button("Thêm món").click()
            page.get_by_label("Tên món").fill("Ốc hương xào bơ tỏi")
            page.get_by_label("Giá nội bộ").fill("85000")
            page.get_by_text("Hồ sơ món ăn",exact=True).click()
            page.get_by_label("Hương vị").fill("Thơm bơ, vị tỏi")
            button("Lưu món").click()
            button("Cài đặt").click()
            page.get_by_label("Giọng văn").fill("Gần gũi")
            page.get_by_text("Khách hàng, dịch vụ và liên kết",exact=True).click()
            page.get_by_label("Khách hàng chính").fill("Nhóm bạn")
            page.get_by_label("Logo góc trên").set_input_files(logo)
            page.get_by_label("Địa chỉ").fill("Địa chỉ thử nghiệm")
            button("Lưu cài đặt").click()
            expect(page.locator("#notice")).to_have_text("Đã lưu cài đặt.")
            button("Kho tư liệu").click()

            def upload(paths, source, allowed):
                button("Nhập tư liệu").click()
                page.locator("input[name=files]").set_input_files(paths)
                page.get_by_label("Nguồn tư liệu").fill(source)
                if allowed:
                    page.get_by_label("Tôi có quyền sử dụng").check()
                button("Lưu tư liệu").click()
                expect(page.get_by_role("dialog")).not_to_be_visible()

            upload([photo,logo],"Ảnh tự chụp",True)
            upload(photo,"Chờ quyền",False)
            button("Thực đơn").click()
            button("Thêm ảnh mẫu").click()
            expect(page.locator("input[name=reference]")).to_be_checked()
            page.locator("input[name=files]").set_input_files(photo)
            page.get_by_label("Nguồn tư liệu").fill("Ảnh tham chiếu")
            page.get_by_label("Tôi có quyền sử dụng").check()
            button("Lưu tư liệu").click()
            expect(page.locator("#main")).to_contain_text("1 ảnh mẫu")
            button("Kho tư liệu").click()
            button("Ảnh mẫu").click()
            expect(page.locator(".tile")).to_have_count(1)
            button("Phân loại").click()
            page.locator("input[name=reference]").uncheck()
            button("Lưu phân loại").click()
            expect(page.locator(".tile")).to_have_count(0)
            button("Tất cả").click()
            page.locator("[data-classify='4']").click()
            page.locator("input[name=reference]").check()
            button("Lưu phân loại").click()
            button("Cài đặt").click()
            with page.expect_download() as bundle:
                button("Tải hồ sơ ZIP").click()
            with zipfile.ZipFile(bundle.value.path()) as archive:
                assert archive.read("02_MonAn/Mon-0001/anh_mau/4.png")==original
                assert "Thơm bơ" in archive.read("02_MonAn/Mon-0001/thong_tin.md").decode()
                assert "Nhóm bạn" in archive.read("01_ThuongHieu/thong_tin_quan.md").decode()
            button("Bài viết").click()
            button("Soạn bài").click()
            page.locator("select[name=item]").select_option("1")
            expect(page.locator("#picker button")).to_have_count(2)
            page.locator("[data-pick='1']").click()
            button("Tạo nháp").click()
            expect(page.locator("#body")).not_to_contain_text("85.000")
            page.get_by_text("Tham khảo khi viết bài",exact=True).click()
            expect(page.locator(".notes")).to_contain_text("Thơm bơ")
            expect(page.locator(".notes img")).to_have_count(1)
            expect(page.locator("#body")).not_to_contain_text("Thơm bơ")
            expect(page.locator("#body")).to_contain_text("Địa chỉ thử nghiệm")
            page.get_by_label("Lời dẫn").fill("Giá 85k")
            expect(page.locator("#reason")).to_contain_text("giá nhập tay")
            page.get_by_label("Lời dẫn").fill("Mời cả nhà!")
            page.get_by_label("Giá trong bài").check()
            page.get_by_label("Giá trên ảnh").check()
            expect(page.locator("#body")).to_contain_text("85.000đ/phần")
            other.goto(url)
            button("Thực đơn",other).click()

            def price(value):
                button("Sửa món",other).click()
                other.get_by_label("Giá nội bộ").fill(str(value))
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
            assert jpeg==ctx.request.get(url+preview).body()
            expect(page.locator("#state")).to_have_text("Đã duyệt")
            page.get_by_label("Lời dẫn").fill("Mời bạn ghé quán.")
            button("Duyệt bài").click()
            expect(page.locator("#state")).to_have_text("Đã duyệt")
            page.get_by_text("Chỉnh vùng cắt").click()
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
            button("Nhân bản thành nháp").click()
            expect(page.locator("#body")).to_contain_text("95.000đ/phần")
            expect(page.locator("#state")).to_have_text("Nháp")
            button("Đổi món và tư liệu").click()
            page.locator("[data-pick='2']").click()
            button("Dùng lựa chọn này").click()
            expect(page.locator("#strip button")).to_have_count(2)
            page.locator("#ratio").select_option("4:5")
            button("Duyệt bài").click()
            with page.expect_download() as album:
                button("Tải album ZIP").click()
            with zipfile.ZipFile(album.value.path()) as archive:
                assert len(archive.namelist())==2
                for name in archive.namelist():
                    with Image.open(archive.open(name)) as img:
                        assert img.size==(1080,1350)

            button("Thực đơn").click()
            button("Sửa món").click()
            other.goto(url)
            button("Thực đơn",other).click()
            price(98000)
            page.get_by_label("Tên món").fill("Tên cũ")
            button("Lưu món").click()
            expect(page.locator("#formError")).to_contain_text("cửa sổ khác")
            button("Hủy").click()
            button("Thực đơn").click()
            expect(page.locator("#main")).to_contain_text("98.000")
            sys.path.insert(0,str(REPO))
            from media import ffmpeg_path
            if ffmpeg_path():
                movie=tmp/"sample.mp4"
                subprocess.run([ffmpeg_path(),"-loglevel","error","-f","lavfi","-i",
                                "color=c=red:s=320x240:r=10","-t","1.2",movie],check=True)
                button("Kho tư liệu").click()
                upload(movie,"Video bếp",True)
                button("Bài viết").click()
                button("Soạn bài").click()
                page.locator("select[name=topic]").select_option("4")
                page.get_by_role("button",name="Video · Video bếp").click()
                button("Tạo nháp").click()
                expect(page.locator("#ratio")).to_have_value("9:16")
                page.get_by_label("Chữ trên toàn đoạn").fill("Mời vào bếp")
                button("Tạo bản xem trước").click()
                expect(button("Duyệt bài")).to_be_visible(timeout=30000)
                expect(page.locator("#preview")).not_to_have_js_property("videoWidth",0,timeout=15000)
                assert page.locator("#preview").evaluate("v=>v.videoHeight/v.videoWidth") > 1.7
                button("Duyệt bài").click(timeout=30000)
                with page.expect_download() as clip:
                    button("Tải video").click()
                assert clip.value.suggested_filename.endswith(".mp4")
                video_bytes=Path(clip.value.path()).read_bytes()
                assert b"ftyp" in video_bytes[:20]
                assert video_bytes==next((root/"renders").glob("*.mp4")).read_bytes()
            assert not outside,outside
            browser.close()
    finally:
        proc.terminate()
        proc.wait(10)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test_flow(Path(tmp))
    print("PASS Chromium: local-only two-window workflow, clipboard, JPEG, archive, application restart.")
