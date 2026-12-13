"""Offline rendering for food photos and short clips."""
import io
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

FONT = Path(__file__).parent / "fonts/DejaVuSans-Bold.ttf"
HEIGHTS = {"1:1": 1080, "4:5": 1350, "9:16": 1920}
CENTER = {"x": 50, "y": 50, "zoom": 100}


class Problem(ValueError):
    pass


def money(facts):
    price = format(facts["price"], ",").replace(",", ".")
    return f"{price}đ/{facts['unit']}"


def store_photo(root, raw):
    try:
        with Image.open(io.BytesIO(raw)) as im:
            ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[im.format]
            if im.width * im.height > 32_000_000:
                raise Problem("Ảnh vượt quá 32 megapixel.")
            im.load()
    except (OSError, KeyError, Image.DecompressionBombError) as exc:
        raise Problem("Hãy chọn ảnh JPEG, PNG hoặc WebP hợp lệ.") from exc
    name = f"images/{uuid.uuid4().hex}.{ext}"
    (root / name).write_bytes(raw)
    return name


def graphics(root, facts, layout):
    height = HEIGHTS[layout["ratio"]]
    layer = Image.new("RGBA", (1080, height))
    if facts["logo"]:
        with Image.open(root / facts["logo"]) as im:
            logo = ImageOps.exif_transpose(im).convert("RGBA")
        logo.thumbnail((172, 116), Image.Resampling.LANCZOS)
        layer.alpha_composite(logo, (1044 - logo.width, 36))
    lines = []
    if layout["title"]:
        lines.append((facts["name"], 58))
    if layout["image_price"]:
        lines.append((money(facts), 46))
    if layout["subtitle"]:
        lines.append((layout["subtitle"], 44))
    if lines:
        draw = ImageDraw.Draw(layer)
        top = height - (245 if layout["ratio"] == "9:16" else 38) - len(lines) * 78
        bottom = top + len(lines) * 78 + 16 if layout["ratio"] == "9:16" else height
        draw.rectangle((0, top - 28, 1080, bottom), fill=(10, 26, 23, 177))
        for line, size in lines:
            font = ImageFont.truetype(str(FONT), size)
            length = draw.textlength(line, font=font)
            if length > 990:
                font = font.font_variant(size=max(1, int(size * 990 / length)))
            draw.text((44, top), line, fill="white", font=font, anchor="lt")
            top += 78
    return layer


def render_photo(root, source, layer, crop, output):
    with Image.open(root / source) as im:
        photo = ImageOps.exif_transpose(im).convert("RGB")
    width, height = photo.size
    scale = min(width / layer.width, height / layer.height) * 100 / crop["zoom"]
    w, h = max(1, round(layer.width * scale)), max(1, round(layer.height * scale))
    x = (width - w) * crop["x"] // 100
    y = (height - h) * crop["y"] // 100
    result = photo.crop((x, y, x+w, y+h)).resize(layer.size, Image.Resampling.LANCZOS)
    result.paste(layer, mask=layer.getchannel("A"))
    result.save(output, format="JPEG", quality=94, subsampling=0)


def ffmpeg_path():
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        return shutil.which("ffmpeg")


def ffmpeg(args, timeout=60):
    exe = ffmpeg_path()
    if not exe:
        raise Problem("Thiếu FFmpeg. Hãy chạy lại Cai-dat.cmd để dùng video.")
    try:
        result = subprocess.run([exe, "-hide_banner", "-nostdin", "-y", *args],
                                capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise Problem("Xử lý quá lâu. Hãy chọn đoạn video ngắn hơn.") from exc
    if result.returncode:
        raise Problem("Không đọc hoặc xuất được tệp. Kiểm tra định dạng và khoảng cắt.")
    return result.stderr.decode(errors="replace")


def probe(path, kind):
    stream = "a" if kind == "audio" else "V"
    log = ffmpeg(["-i", path, "-map", f"0:{stream}:0", "-t", "0.1", "-f", "null", "-"])
    match = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    if not match:
        raise Problem("Không đọc được thời lượng tệp.")
    hours, minutes, seconds = match.groups()
    duration = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    if duration <= 0:
        raise Problem("Tệp không có nội dung.")
    return duration, "Audio:" in log


def render_video(root, asset, music, layer, layout, output):
    start, end = layout["start"], layout["end"] or asset["duration"]
    if not start < end <= asset["duration"] + 0.01:
        raise Problem("Kiểm tra lại giây bắt đầu và kết thúc video.")
    crop = layout["crops"][str(asset["id"])]
    w, h = layer.size
    zw, zh = (round(n * crop["zoom"] / 200) * 2 for n in (w, h))
    video = (f"[0:V:0]scale={zw}:{zh}:force_original_aspect_ratio=increase,"
             f"crop={w}:{h}:(iw-ow)*{crop['x']}/100:(ih-oh)*{crop['y']}/100,"
             "setsar=1[base];[base][1:v]overlay=0:0:format=auto,format=yuv420p[v]")
    with tempfile.TemporaryDirectory() as tmp:
        overlay = Path(tmp) / "overlay.png"
        layer.save(overlay)
        args = ["-ss", str(start), "-i", root / asset["file"], "-i", overlay]
        audio = []
        if music:
            args += ["-stream_loop", "-1", "-i", root / music["file"]]
            video += ";[2:a:0]volume=0.25[bg]"
            audio = ["-map", "[bg]"]
            if asset["has_audio"] and not layout["mute"]:
                video += ";[0:a:0][bg]amix=inputs=2:duration=longest:normalize=0[mix]"
                audio = ["-map", "[mix]"]
        elif not layout["mute"]:
            audio = ["-map", "0:a:0?"]
        ffmpeg([*args, "-filter_complex", video, "-map", "[v]", *audio,
                "-t", str(end-start), "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "21", "-threads", "4", "-c:a", "aac", "-movflags", "+faststart",
                "-map_metadata", "-1", output], timeout=1200)


def poster(path):
    ffmpeg(["-i", path, "-map", "0:V:0", "-frames:v", "1", "-vf", "scale=480:-2",
            path.with_suffix(".jpg")])


def browser_copy(source, output):
    # Some Chromium builds lack an H.264 decoder. Keep the original MP4 for export.
    ffmpeg(["-i", source, "-map", "0:V:0", "-map", "0:a:0?", "-vf", "scale=540:-2",
            "-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "6", "-threads", "4",
            "-c:a", "libopus", output], timeout=1200)
