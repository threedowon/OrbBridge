"""Windows wallpaper settings GUI. Build with build/wallpaper.bat."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk
from PIL import Image, ImageDraw, ImageFont, ImageTk

PC_NAME = "voiceorb-pc-1"
FONT_SIZE = 200
FONT_COLOR = (255, 255, 255)
BACKGROUND_COLOR = (0, 0, 0)
POSITION = "center"
POSITIONS = {"가운데": "center", "왼쪽 위": "left-top", "오른쪽 아래": "right-bottom"}
DEFAULTS = dict(pc_name=PC_NAME, font_size=FONT_SIZE, font_color=FONT_COLOR,
                background_color=BACKGROUND_COLOR, position=POSITION)


def data_directory():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "VoiceOrbWallpaper"


def validate_settings(settings):
    name = settings["pc_name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("표시할 PC 이름을 입력하세요.")
    if len(name) > 100 or any(ord(char) < 32 for char in name):
        raise ValueError("PC 이름은 줄바꿈 없이 100자 이내로 입력하세요.")
    size = settings["font_size"]
    if type(size) is not int or not 10 <= size <= 1000:
        raise ValueError("글자 크기는 10~1000 사이의 정수로 입력하세요.")
    if settings["position"] not in POSITIONS.values():
        raise ValueError("표시 위치를 선택하세요.")
    for key in ("font_color", "background_color"):
        color = settings[key]
        if not isinstance(color, (list, tuple)) or len(color) != 3 or any(
            type(value) is not int or not 0 <= value <= 255 for value in color
        ):
            raise ValueError("색상은 0~255 범위의 RGB 값이어야 합니다.")
    return {**settings, "pc_name": name.strip()}


def load_settings():
    try:
        saved = json.loads((data_directory() / "settings.json").read_text(encoding="utf-8"))
        return validate_settings({key: saved.get(key, value) for key, value in DEFAULTS.items()})
    except (OSError, ValueError, TypeError, AttributeError):
        return DEFAULTS.copy()


def render_wallpaper(settings, resolution):
    settings = validate_settings(settings)
    width, height = resolution
    image = Image.new("RGB", resolution, tuple(settings["background_color"]))
    draw = ImageDraw.Draw(image)
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    font = None
    for filename in ("malgun.ttf", "segoeui.ttf", "arial.ttf"):
        try:
            font = ImageFont.truetype(str(fonts / filename), settings["font_size"])
            break
        except OSError:
            continue
    if font is None:
        raise OSError("Windows 기본 글꼴을 찾을 수 없습니다.")
    left, top, right, bottom = draw.textbbox((0, 0), settings["pc_name"], font=font)
    text_width, text_height = right - left, bottom - top
    margin = min(40, width // 10, height // 10)
    if text_width > width - 2 * margin or text_height > height - 2 * margin:
        raise ValueError("글자가 화면을 벗어납니다. PC 이름을 줄이거나 글자 크기를 낮추세요.")
    if settings["position"] == "center":
        x, y = (width - text_width) // 2, (height - text_height) // 2
    elif settings["position"] == "left-top":
        x, y = margin, margin
    else:
        x, y = width - text_width - margin, height - text_height - margin
    draw.text((x - left, y - top), settings["pc_name"], font=font, fill=tuple(settings["font_color"]))
    return image


def screen_resolution():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def apply_wallpaper(path):
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    update = user32.SystemParametersInfoW
    update.argtypes = [wintypes.UINT, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
    update.restype = wintypes.BOOL
    if not update(20, 0, str(path.resolve()), 0x01 | 0x02):
        raise ctypes.WinError(ctypes.get_last_error())


def color_hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


class WallpaperApp:
    def __init__(self, root):
        self.root = root
        self.pending_preview = None
        self.preview_image = None
        root.title("VoiceOrb 바탕화면 설정")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(root)
        style.theme_use("vista" if "vista" in style.theme_names() else "clam")
        style.configure("TLabel", font=("맑은 고딕", 10))
        style.configure("TButton", font=("맑은 고딕", 10), padding=6)
        frame = ttk.Frame(root, padding=20)
        frame.grid()
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, text="PC 이름으로 바탕화면 만들기", font=("맑은 고딕", 16, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 5))
        ttk.Label(frame, text="표시할 이름과 색상을 선택한 후 적용하세요.").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(0, 16))
        settings = load_settings()
        self.name = tk.StringVar(value=settings["pc_name"])
        self.size = tk.StringVar(value=str(settings["font_size"]))
        self.position = tk.StringVar(value=next(k for k, v in POSITIONS.items() if v == settings["position"]))
        self.colors = {key: tuple(settings[key]) for key in ("font_color", "background_color")}
        ttk.Label(frame, text="표시할 PC 이름").grid(row=2, column=0, sticky="w", padx=(0, 15))
        ttk.Entry(frame, textvariable=self.name, width=35, font=("맑은 고딕", 11)).grid(
            row=2, column=1, columnspan=2, sticky="ew", pady=6)
        ttk.Label(frame, text="글자 크기 (px)").grid(row=3, column=0, sticky="w")
        ttk.Spinbox(frame, from_=10, to=1000, increment=10, textvariable=self.size, width=12).grid(
            row=3, column=1, sticky="w", pady=6)
        self.color_labels = {}
        for row, key, title in ((4, "font_color", "글자 색상"), (5, "background_color", "배경 색상")):
            ttk.Label(frame, text=title).grid(row=row, column=0, sticky="w")
            label = tk.Label(frame, width=30, relief="solid", borderwidth=1, padx=8, pady=5)
            label.grid(row=row, column=1, sticky="ew", pady=6)
            self.color_labels[key] = label
            ttk.Button(frame, text="색상 선택…", command=lambda k=key: self.choose_color(k)).grid(
                row=row, column=2, padx=(10, 0))
        ttk.Label(frame, text="표시 위치").grid(row=6, column=0, sticky="w")
        ttk.Combobox(frame, textvariable=self.position, values=list(POSITIONS), state="readonly", width=20).grid(
            row=6, column=1, sticky="w", pady=6)
        self.resolution_label = ttk.Label(frame)
        self.resolution_label.grid(row=7, column=0, columnspan=3, sticky="w", pady=(14, 6))
        self.canvas = tk.Canvas(frame, width=540, height=240, bg="#e6e8eb", highlightthickness=0)
        self.canvas.grid(row=8, column=0, columnspan=3)
        self.status = tk.StringVar()
        ttk.Label(frame, textvariable=self.status, wraplength=540, foreground="#555555").grid(
            row=9, column=0, columnspan=3, sticky="w", pady=(8, 12))
        buttons = ttk.Frame(frame)
        buttons.grid(row=10, column=0, columnspan=3, sticky="e")
        ttk.Button(buttons, text="기본값 복원", command=self.reset).pack(side="left", padx=(0, 10))
        self.apply_button = ttk.Button(buttons, text="바탕화면에 적용", command=self.apply)
        self.apply_button.pack(side="left")
        for variable in (self.name, self.size, self.position):
            variable.trace_add("write", self.schedule_preview)
        self.refresh_color_labels()
        self.update_preview()

    def settings(self):
        try:
            size = int(self.size.get())
        except ValueError:
            raise ValueError("글자 크기는 10~1000 사이의 정수로 입력하세요.") from None
        return validate_settings(dict(pc_name=self.name.get(), font_size=size,
                                      position=POSITIONS.get(self.position.get()), **self.colors))

    def refresh_color_labels(self):
        for key, label in self.color_labels.items():
            rgb = self.colors[key]
            foreground = "#000000" if sum(rgb) > 384 else "#ffffff"
            label.configure(text=f"RGB {rgb}   {color_hex(rgb).upper()}", bg=color_hex(rgb), fg=foreground)

    def choose_color(self, key):
        rgb, _ = colorchooser.askcolor(color_hex(self.colors[key]), parent=self.root, title="색상 선택")
        if rgb is not None:
            self.colors[key] = tuple(round(value) for value in rgb)
            self.refresh_color_labels()
            self.schedule_preview()

    def schedule_preview(self, *_):
        if self.pending_preview is not None:
            self.root.after_cancel(self.pending_preview)
        self.pending_preview = self.root.after(180, self.update_preview)

    def update_preview(self):
        self.pending_preview = None
        self.canvas.delete("all")
        try:
            resolution = screen_resolution()
            self.resolution_label.configure(text=f"미리보기 · 주 모니터 {resolution[0]} × {resolution[1]} 기준")
            image = render_wallpaper(self.settings(), resolution)
            image.thumbnail((540, 240), Image.Resampling.LANCZOS)
            self.preview_image = ImageTk.PhotoImage(image)
            self.canvas.create_image(270, 120, image=self.preview_image)
            self.apply_button.state(["!disabled"])
            self.status.set("실제 PC 이름은 바뀌지 않습니다. 배경에 표시되는 문구만 변경합니다.")
        except (ValueError, OSError) as error:
            self.apply_button.state(["disabled"])
            self.status.set(str(error))

    def reset(self):
        self.name.set(PC_NAME)
        self.size.set(str(FONT_SIZE))
        self.position.set("가운데")
        self.colors = dict(font_color=FONT_COLOR, background_color=BACKGROUND_COLOR)
        self.refresh_color_labels()
        self.schedule_preview()

    def apply(self):
        try:
            settings = self.settings()
            image = render_wallpaper(settings, screen_resolution())
            directory = data_directory()
            directory.mkdir(parents=True, exist_ok=True)
            # Alternate paths to avoid Windows reusing a cached previous image.
            candidates = [directory / "wallpaper.bmp", directory / "wallpaper-alternate.bmp"]
            output = min(candidates, key=lambda p: p.stat().st_mtime_ns if p.exists() else -1)
            image.save(output, "BMP")
            apply_wallpaper(output)
        except (ValueError, OSError) as error:
            messagebox.showerror("적용 실패", str(error), parent=self.root)
            return
        try:
            temporary = directory / "settings.json.tmp"
            temporary.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(directory / "settings.json")
        except OSError as error:
            messagebox.showwarning("설정 저장 실패", f"바탕화면은 적용했지만 마지막 설정을 저장하지 못했습니다.\n{error}", parent=self.root)
            return
        self.status.set(f"적용 완료 · {settings['pc_name']}")
        messagebox.showinfo("적용 완료", "바탕화면을 변경하고 설정을 저장했습니다.", parent=self.root)

    def close(self):
        if self.pending_preview is not None:
            self.root.after_cancel(self.pending_preview)
        self.root.destroy()


def main():
    if os.name != "nt":
        raise SystemExit("이 프로그램은 Windows 전용입니다.")
    ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    WallpaperApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
