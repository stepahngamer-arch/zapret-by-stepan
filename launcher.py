"""Zapret Launcher — компактный GUI для управления Zapret / TgWsProxy."""

from __future__ import annotations

import ctypes
import ssl
import subprocess
import sys
import threading
import tkinter as tk
import urllib.request
import winreg
from pathlib import Path
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Final

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY: Final[bool] = True
except ImportError:
    pystray = None  # type: ignore[assignment]
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    HAS_TRAY: Final[bool] = False

if TYPE_CHECKING:
    from PIL.Image import Image as PILImage
    from pystray import Icon as TrayIcon

IS_WINDOWS: Final[bool] = sys.platform == "win32"
CREATE_NO_WINDOW: Final[int] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

type StrategyArgs = list[str]
type StrategiesMap = dict[str, StrategyArgs]


def _get_base_dir() -> Path:
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        if sys.executable:
            candidates.append(Path(sys.executable).resolve().parent)
        if sys.argv and sys.argv[0]:
            candidates.append(Path(sys.argv[0]).resolve().parent)
    try:
        candidates.append(Path(__file__).resolve().parent)
    except NameError:
        pass
    for d in candidates:
        if (d / "winws.exe").is_file():
            return d
    for d in candidates:
        if d.is_dir():
            return d
    return Path.cwd()


BASE_DIR: Final[Path] = _get_base_dir()
LIST_FILE: Final[Path] = BASE_DIR / "my-list.txt"
WINWS_EXE: Final[Path] = BASE_DIR / "winws.exe"
PROXY_FILE: Final[Path] = BASE_DIR / "proxy.txt"
TG_PROXY_EXE: Final[Path] = BASE_DIR / "TgWsProxy.exe"
STRATEGY_FILE: Final[Path] = BASE_DIR / "strategy.txt"

RUN_KEY: Final[str] = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_NAME: Final[str] = "MyZapretLauncher"

STRATEGIES: Final[StrategiesMap] = {
    "Стандарт (YouTube + Сайты)": [
        "--wf-tcp=80,443", "--wf-udp=443", "--filter-tcp=80", "--hostlist=my-list.txt",
        "--dpi-desync=fake,split2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=badseq", "--new",
        "--filter-tcp=443", "--hostlist=my-list.txt", "--dpi-desync=fake,multisplit",
        "--dpi-desync-split-pos=1,midsld", "--dpi-desync-autottl=2", "--dpi-desync-fooling=badseq",
        "--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--dpi-desync=fake",
        "--dpi-desync-repeats=6", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ],
    "Усиленный (Twitter / X)": [
        "--wf-tcp=80,443", "--wf-udp=443", "--filter-tcp=80", "--hostlist=my-list.txt",
        "--dpi-desync=fake,disorder2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=md5sig", "--new",
        "--filter-tcp=443", "--hostlist=my-list.txt", "--dpi-desync=fake,disorder2",
        "--dpi-desync-split-pos=2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=md5sig,badseq",
        "--dpi-desync-repeats=6", "--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--dpi-desync=fake",
        "--dpi-desync-repeats=8", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ],
    "Агрессивный": [
        "--wf-tcp=80,443", "--wf-udp=443", "--filter-tcp=443", "--hostlist=my-list.txt",
        "--dpi-desync=multisplit", "--dpi-desync-split-seqovl=652", "--dpi-desync-split-pos=2",
        "--dpi-desync-split-seqovl-pattern=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--dpi-desync=fake",
        "--dpi-desync-repeats=10", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ],
    "Telegram (Обход + Звонки)": [
        "--wf-tcp=80,443,5222", "--wf-udp=443,3478,50000-50100",
        "--filter-tcp=443,5222", "--hostlist=my-list.txt", "--ipset=ipset-telegram.txt",
        "--dpi-desync=fake,split2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=badseq",
        "--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--ipset=ipset-telegram.txt",
        "--dpi-desync=fake", "--dpi-desync-repeats=6",
        "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ],
}

FILE_ARG_KEYS: Final[frozenset[str]] = frozenset({
    "--hostlist", "--ipset", "--dpi-desync-fake-tls",
    "--dpi-desync-fake-quic", "--dpi-desync-split-seqovl-pattern",
})

# Расширенный список: добавлены домены иконок/аватарок/превью YouTube,
# которые хостятся на Google CDN (ggpht.com, googleusercontent.com).
DEFAULT_DOMAINS: Final[tuple[str, ...]] = (
    # Telegram
    "t.me", "telegram.org", "web.telegram.org", "telegram.me",
    # Twitter / X
    "x.com", "twitter.com", "twimg.com", "t.co",
    # YouTube — видео и стриминг
    "youtube.com", "youtu.be", "googlevideo.com", "ytimg.com",
    "youtube-nocookie.com", "redirector.googlevideo.com",
    # YouTube — иконки каналов, аватарки, превью (Google CDN)
    "yt3.ggpht.com", "yt4.ggpht.com", "ggpht.com",
    "yt3.googleusercontent.com", "yt4.googleusercontent.com",
    "lh3.googleusercontent.com", "googleusercontent.com",
    # YouTube — API и UI-статика
    "youtubei.googleapis.com", "gstatic.com",
)

_CTRL_SHORTCUTS: Final[dict[str, str]] = {
    "v": "<<Paste>>", "c": "<<Copy>>", "x": "<<Cut>>", "a": "<<SelectAll>>",
}

BG: Final[str] = "#0E0E10"
BG_SOFT: Final[str] = "#17171A"
BG_FIELD: Final[str] = "#1E1E22"
FG: Final[str] = "#F5F5F7"
FG_MUTED: Final[str] = "#8A8A92"
FG_ON: Final[str] = "#5BE37D"
FG_OFF: Final[str] = "#E35B5B"
ACCENT: Final[str] = "#FFFFFF"


def _resolve_strategy_args(args: list[str]) -> list[str]:
    result: list[str] = []
    for arg in args:
        key, sep, val = arg.partition("=")
        if (
            arg.startswith("--")
            and sep
            and key in FILE_ARG_KEYS
            and val
            and not Path(val).is_absolute()
        ):
            result.append(f"{key}={BASE_DIR / val}")
        else:
            result.append(arg)
    return result


# --------------------------------------------------------------------------- #
#                       Права администратора / UAC                            #
# --------------------------------------------------------------------------- #

def _is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def _relaunch_as_admin() -> bool:
    params = "" if getattr(sys, "frozen", False) else f'"{Path(__file__).resolve()}"'
    try:
        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, params, str(BASE_DIR), 1,
        )
    except (AttributeError, OSError):
        return False
    return ret > 32


def _ensure_admin_or_exit() -> None:
    if _is_admin():
        return
    if _relaunch_as_admin():
        sys.exit(0)
    ctypes.windll.user32.MessageBoxW(
        0, "Для работы требуются права администратора.", "Zapret Launcher", 0x10,
    )
    sys.exit(1)


# --------------------------------------------------------------------------- #
#                                  GUI                                        #
# --------------------------------------------------------------------------- #

class ZapretLauncher:
    """Главное окно лаунчера."""

    WINDOW_W = 300
    WINDOW_H = 460

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Zapret Launcher")
        self.root.geometry(f"{self.WINDOW_W}x{self.WINDOW_H}")
        self.root.resizable(False, False)
        self.root.overrideredirect(True)
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close_window)

        self.is_searching: bool = False
        self._stop_event = threading.Event()
        self._tray_icon: TrayIcon | None = None
        self._status_after_id: str | None = None
        self._pre_search_strategy: str = ""
        self._drag_dx: int = 0
        self._drag_dy: int = 0

        self._setup_styles()
        self._setup_hotkeys()
        self._build_ui()

        self.load_saved_proxy()
        list_changed = self._ensure_default_domains()
        self.load_sites()
        self._init_tray_icon()
        self.check_status()

        # если список обновился, а winws уже работает — перезапускаем,
        # чтобы он подхватил новые домены (иконки YouTube и т.д.)
        if list_changed and self.is_winws_running():
            self.root.after(1500, self.start_zapret)

        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        x = screen_w - self.WINDOW_W - 20
        y = 20
        self.root.geometry(f"{self.WINDOW_W}x{self.WINDOW_H}+{x}+{y}")
        self.root.after(100, self._set_appwindow)

    # ---------------------------------------------------------------- UI --- #
    def _build_ui(self) -> None:
        root = self.root

        header = tk.Frame(root, bg=BG, height=34)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        for w in (header,):
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<ButtonRelease-1>", self._stop_move)
            w.bind("<B1-Motion>", self._do_move)

        title_lbl = tk.Label(
            header, text="⚡ ZAPRET", font=("Segoe UI", 10, "bold"),
            bg=BG, fg=FG,
        )
        title_lbl.pack(side="left", padx=12)
        title_lbl.bind("<ButtonPress-1>", self._start_move)
        title_lbl.bind("<ButtonRelease-1>", self._stop_move)
        title_lbl.bind("<B1-Motion>", self._do_move)

        close_btn = tk.Label(
            header, text="✕", font=("Segoe UI", 11),
            bg=BG, fg=FG_MUTED, cursor="hand2",
        )
        close_btn.pack(side="right", padx=(0, 12))
        close_btn.bind("<Button-1>", lambda _e: self.on_close_window())
        close_btn.bind("<Enter>", lambda _e: close_btn.config(fg=FG_OFF))
        close_btn.bind("<Leave>", lambda _e: close_btn.config(fg=FG_MUTED))

        min_btn = tk.Label(
            header, text="—", font=("Segoe UI", 10, "bold"),
            bg=BG, fg=FG_MUTED, cursor="hand2",
        )
        min_btn.pack(side="right", padx=(0, 8))
        min_btn.bind("<Button-1>", lambda _e: self._minimize_window())
        min_btn.bind("<Enter>", lambda _e: min_btn.config(fg=FG))
        min_btn.bind("<Leave>", lambda _e: min_btn.config(fg=FG_MUTED))

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=12, pady=(4, 10))

        status_row = tk.Frame(body, bg=BG)
        status_row.pack(fill="x", pady=(2, 10))
        self.status_dot = tk.Label(status_row, text="●", font=("Segoe UI", 12), bg=BG, fg=FG_OFF)
        self.status_dot.pack(side="left")
        self.status_lbl = tk.Label(
            status_row, text="ZAPRET: ВЫКЛ", font=("Segoe UI", 9, "bold"),
            bg=BG, fg=FG_MUTED, padx=6,
        )
        self.status_lbl.pack(side="left")

        strat_row = tk.Frame(body, bg=BG)
        strat_row.pack(fill="x", pady=(0, 6))

        self.strategy_var = tk.StringVar(value=self._load_saved_strategy())
        cb = ttk.Combobox(
            strat_row, textvariable=self.strategy_var,
            values=list(STRATEGIES.keys()), state="readonly",
            font=("Segoe UI", 9),
        )
        cb.pack(side="left", expand=True, fill="x", padx=(0, 6), ipady=2)

        self.auto_btn = tk.Button(
            strat_row, text="AUTO", font=("Segoe UI", 8, "bold"),
            bg=BG_SOFT, fg=FG, width=5, relief="flat", bd=0,
            cursor="hand2", command=self.start_auto_find,
            activebackground=BG_FIELD, activeforeground=FG,
        )
        self.auto_btn.pack(side="right")

        self.power_btn = tk.Button(
            body, text="ЗАПУСТИТЬ", font=("Segoe UI", 10, "bold"),
            bg=ACCENT, fg="#000000", relief="flat", bd=0,
            cursor="hand2", command=self._toggle_zapret,
            activebackground="#DDDDDD", activeforeground="#000000",
        )
        self.power_btn.pack(fill="x", pady=(4, 10), ipady=8)

        tg_row = tk.Frame(body, bg=BG)
        tg_row.pack(fill="x", pady=(0, 6))

        self.tg_status_lbl = tk.Label(
            tg_row, text="TG ПРОКСИ", font=("Segoe UI", 9),
            bg=BG, fg=FG_MUTED, anchor="w",
        )
        self.tg_status_lbl.pack(side="left")

        tk.Button(
            tg_row, text="ВЫКЛ", font=("Segoe UI", 8, "bold"),
            bg=BG_SOFT, fg=FG, width=5, relief="flat", bd=0,
            cursor="hand2", command=self.stop_tg_proxy,
            activebackground=BG_FIELD, activeforeground=FG,
        ).pack(side="right", padx=(4, 0))

        tk.Button(
            tg_row, text="ВКЛ", font=("Segoe UI", 8, "bold"),
            bg=BG_SOFT, fg=FG, width=5, relief="flat", bd=0,
            cursor="hand2", command=self.start_tg_proxy,
            activebackground=BG_FIELD, activeforeground=FG,
        ).pack(side="right")

        proxy_row = tk.Frame(body, bg=BG)
        proxy_row.pack(fill="x", pady=(0, 6))

        self.proxy_status_lbl = tk.Label(
            proxy_row, text="ПРОКСИ", font=("Segoe UI", 9),
            bg=BG, fg=FG_MUTED, anchor="w",
        )
        self.proxy_status_lbl.pack(side="left")

        tk.Button(
            proxy_row, text="OFF", font=("Segoe UI", 8, "bold"),
            bg=BG_SOFT, fg=FG, width=4, relief="flat", bd=0,
            cursor="hand2", command=self.disable_proxy,
            activebackground=BG_FIELD, activeforeground=FG,
        ).pack(side="right", padx=(4, 0))

        tk.Button(
            proxy_row, text="ON", font=("Segoe UI", 8, "bold"),
            bg=BG_SOFT, fg=FG, width=4, relief="flat", bd=0,
            cursor="hand2", command=self.enable_proxy,
            activebackground=BG_FIELD, activeforeground=FG,
        ).pack(side="right")

        self.proxy_entry = tk.Entry(
            proxy_row, font=("Consolas", 9), bg=BG_FIELD, fg=FG,
            insertbackground=FG, relief="flat", justify="center",
        )
        self.proxy_entry.pack(side="right", fill="x", expand=True, padx=(4, 4), ipady=2)

        tk.Label(
            body, text="СПИСОК САЙТОВ", font=("Segoe UI", 8, "bold"),
            bg=BG, fg=FG_MUTED, anchor="w",
        ).pack(fill="x", pady=(6, 4))

        input_row = tk.Frame(body, bg=BG)
        input_row.pack(fill="x", pady=(0, 6))

        self.site_entry = tk.Entry(
            input_row, font=("Segoe UI", 9), bg=BG_FIELD, fg=FG,
            insertbackground=FG, relief="flat",
        )
        self.site_entry.pack(side="left", expand=True, fill="x", padx=(0, 4), ipady=3)
        self.site_entry.bind("<Return>", lambda _e: self.add_site())

        tk.Button(
            input_row, text="+", font=("Segoe UI", 10, "bold"),
            bg=BG_SOFT, fg=FG, width=2, relief="flat", bd=0,
            cursor="hand2", command=self.add_site,
            activebackground=BG_FIELD, activeforeground=FG,
        ).pack(side="right", padx=(0, 4))

        tk.Button(
            input_row, text="🗑", font=("Segoe UI", 8),
            bg=BG_SOFT, fg=FG, width=2, relief="flat", bd=0,
            cursor="hand2", command=self.delete_site,
            activebackground=BG_FIELD, activeforeground=FG,
        ).pack(side="right")

        list_row = tk.Frame(body, bg=BG)
        list_row.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_row, width=8)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.listbox = tk.Listbox(
            list_row, font=("Consolas", 8), bg=BG_FIELD, fg=FG,
            selectbackground=BG_SOFT, relief="flat",
            yscrollcommand=scrollbar.set, highlightthickness=0, bd=0,
        )
        self.listbox.pack(side=tk.LEFT, fill="both", expand=True)
        self.listbox.bind("<Delete>", lambda _e: self.delete_site())
        scrollbar.config(command=self.listbox.yview)

        bottom = tk.Frame(body, bg=BG)
        bottom.pack(fill="x", pady=(8, 0))

        self.autostart_var = tk.BooleanVar(value=self._is_autostart_enabled())
        tk.Checkbutton(
            bottom, text="Автозапуск", variable=self.autostart_var,
            command=self._toggle_autostart, font=("Segoe UI", 8),
            bg=BG, fg=FG_MUTED, selectcolor=BG_FIELD,
            activebackground=BG, activeforeground=FG,
            highlightthickness=0, bd=0,
        ).pack(side="left")

        tk.Button(
            bottom, text="В ТРЕЙ", font=("Segoe UI", 8, "bold"),
            bg=BG, fg=FG_MUTED, relief="flat", bd=0,
            cursor="hand2", command=self.hide_to_tray,
            activebackground=BG, activeforeground=FG,
        ).pack(side="right")

    def _setup_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TCombobox",
            fieldbackground=BG_FIELD, background=BG_SOFT,
            foreground=FG, arrowcolor=FG,
            bordercolor=BG, lightcolor=BG, darkcolor=BG,
            selectbackground=BG_FIELD, selectforeground=FG,
            padding=4,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", BG_FIELD)],
            selectbackground=[("readonly", BG_FIELD)],
            foreground=[("readonly", FG)],
        )
        self.root.option_add("*TCombobox*Listbox.background", BG_FIELD)
        self.root.option_add("*TCombobox*Listbox.foreground", FG)
        self.root.option_add("*TCombobox*Listbox.selectBackground", BG_SOFT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", FG)

    def _setup_hotkeys(self) -> None:
        def on_key_press(event: tk.Event[tk.Misc]) -> str | None:
            if not (event.state & 0x0004):
                return None
            seq = _CTRL_SHORTCUTS.get(event.keysym.lower())
            if seq is None:
                return None
            event.widget.event_generate(seq)
            return "break"

        self.root.bind_all("<KeyPress>", on_key_press)

    # ------------------------------------------------------------- Window --- #
    def _start_move(self, event: tk.Event[tk.Misc]) -> None:
        self._drag_dx = event.x_root - self.root.winfo_x()
        self._drag_dy = event.y_root - self.root.winfo_y()

    def _stop_move(self, _event: tk.Event[tk.Misc]) -> None:
        pass

    def _do_move(self, event: tk.Event[tk.Misc]) -> None:
        x = event.x_root - self._drag_dx
        y = event.y_root - self._drag_dy
        self.root.geometry(f"+{x}+{y}")

    def _set_appwindow(self) -> None:
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            GWL_EXSTYLE = -20
            WS_EX_APPWINDOW = 0x00040000
            WS_EX_TOOLWINDOW = 0x00000080
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            style = (style & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
            self.root.withdraw()
            self.root.after(10, self.root.deiconify)
        except (AttributeError, OSError, tk.TclError):
            pass

    def _minimize_window(self) -> None:
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            ctypes.windll.user32.ShowWindow(hwnd, 6)
        except (AttributeError, OSError, tk.TclError):
            self.hide_to_tray()

    # ------------------------------------------------------------- Tray ---- #
    def _create_tray_image(self) -> PILImage:
        assert Image is not None and ImageDraw is not None
        img = Image.new("RGB", (64, 64), color="#000000")
        draw = ImageDraw.Draw(img)
        draw.ellipse((4, 4, 60, 60), fill="#FFFFFF")
        draw.polygon(
            [(34, 14), (20, 36), (32, 36), (28, 50), (44, 28), (32, 28)],
            fill="#000000",
        )
        return img

    def _init_tray_icon(self) -> None:
        if not HAS_TRAY:
            return
        assert pystray is not None
        menu = pystray.Menu(
            pystray.MenuItem(
                "Открыть",
                lambda _icon, _item: self.root.after(0, self._restore_window),
                default=True,
            ),
            pystray.MenuItem(
                "Запустить всё",
                lambda _icon, _item: self.root.after(0, self.start_all),
            ),
            pystray.MenuItem(
                "Остановить всё",
                lambda _icon, _item: self.root.after(0, self.stop_all),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Выход", lambda _icon, _item: self.quit_app()),
        )
        self._tray_icon = pystray.Icon(
            "Zapret", self._create_tray_image(), "Zapret Launcher", menu,
        )
        threading.Thread(target=self._tray_icon.run, daemon=True).start()

    def hide_to_tray(self) -> None:
        if HAS_TRAY:
            self.root.withdraw()
        else:
            self.root.iconify()

    def _restore_window(self) -> None:
        self.root.deiconify()
        self.root.lift()

    def on_close_window(self) -> None:
        if HAS_TRAY:
            self.hide_to_tray()
        else:
            self.quit_app()

    def quit_app(self) -> None:
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, self.quit_app)
            return
        self._stop_event.set()
        self.stop_all()
        if self._status_after_id is not None:
            try:
                self.root.after_cancel(self._status_after_id)
            except tk.TclError:
                pass
            self._status_after_id = None
        if self._tray_icon is not None:
            self._tray_icon.stop()
        self.root.destroy()

    def start_all(self) -> None:
        self.start_zapret()
        if TG_PROXY_EXE.exists():
            self.start_tg_proxy()

    def stop_all(self) -> None:
        self.stop_zapret()
        self.stop_tg_proxy()
        if self._is_proxy_enabled():
            self.disable_proxy()

    # ---------------------------------------------------------- Autostart --- #
    def _is_autostart_enabled(self) -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, AUTOSTART_NAME)
                return True
        except OSError:
            return False

    def _toggle_autostart(self) -> None:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_ALL_ACCESS,
            ) as key:
                if self.autostart_var.get():
                    exe = f'"{sys.executable}"'
                    if not getattr(sys, "frozen", False):
                        exe += f' "{Path(__file__).resolve()}"'
                    winreg.SetValueEx(key, AUTOSTART_NAME, 0, winreg.REG_SZ, exe)
                else:
                    try:
                        winreg.DeleteValue(key, AUTOSTART_NAME)
                    except FileNotFoundError:
                        pass
        except OSError as exc:
            messagebox.showerror("Ошибка", f"Не удалось изменить автозапуск:\n{exc}")

    # ------------------------------------------------------------ Process --- #
    @staticmethod
    def _kill_process(name: str) -> None:
        subprocess.run(
            ["taskkill", "/f", "/im", name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )

    @staticmethod
    def _running_processes() -> set[str]:
        try:
            raw = subprocess.check_output(
                ["tasklist", "/FO", "CSV", "/NH"],
                encoding="cp866",
                errors="ignore",
                creationflags=CREATE_NO_WINDOW,
            )
        except (subprocess.SubprocessError, OSError):
            return set()
        return {
            line.split(",", 1)[0].strip('"').lower()
            for line in raw.splitlines()
            if line.strip()
        }

    def is_winws_running(self) -> bool:
        return "winws.exe" in self._running_processes()

    def is_tg_proxy_running(self) -> bool:
        return "tgwsproxy.exe" in self._running_processes()

    # ---------------------------------------------------------- Strategy ---- #
    def _load_saved_strategy(self) -> str:
        try:
            saved = STRATEGY_FILE.read_text(encoding="utf-8").strip()
            if saved in STRATEGIES:
                return saved
        except OSError:
            pass
        return next(iter(STRATEGIES))

    def save_strategy(self) -> None:
        if self.is_searching:
            return
        try:
            STRATEGY_FILE.write_text(self.strategy_var.get(), encoding="utf-8")
        except OSError:
            pass

    def start_auto_find(self) -> None:
        if self.is_searching:
            return
        if not WINWS_EXE.exists():
            messagebox.showerror(
                "Ошибка", f"Файл winws.exe не найден!\n\nИщу здесь:\n{WINWS_EXE}",
            )
            return
        self._pre_search_strategy = self.strategy_var.get()
        self.is_searching = True
        self.auto_btn.config(state="disabled", text="...")
        threading.Thread(target=self._auto_find_worker, daemon=True).start()

    @staticmethod
    def _test_connection() -> bool:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        for url in ("https://youtube.com", "https://x.com"):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=3, context=ctx) as resp:
                    if resp.status in (200, 204):
                        return True
            except Exception:
                continue
        return False

    def _begin_testing(self, name: str) -> None:
        self.strategy_var.set(name)
        self.status_lbl.config(text=f"ТЕСТ: {name[:15]}...", fg=FG)
        self.status_dot.config(fg="#FFAA33")

    def _auto_find_worker(self) -> None:
        found_name: str | None = None
        for name in STRATEGIES:
            if self._stop_event.is_set():
                return
            try:
                self.root.after(0, self._begin_testing, name)
                self.root.after(0, self.start_zapret)
            except tk.TclError:
                return
            if self._stop_event.wait(2.5):
                return
            if self._test_connection():
                found_name = name
                break

        def finish() -> None:
            self.is_searching = False
            self.auto_btn.config(state="normal", text="AUTO")
            if found_name is not None:
                self.strategy_var.set(found_name)
                self.save_strategy()
                messagebox.showinfo("Успех", f"Найдена стратегия:\n{found_name}")
            else:
                self.strategy_var.set(self._pre_search_strategy)
                self.stop_zapret()
                messagebox.showwarning("Не найдено", "Ни одна стратегия не подошла.")

        try:
            self.root.after(0, finish)
        except tk.TclError:
            pass

    def start_zapret(self) -> None:
        if not WINWS_EXE.exists():
            messagebox.showerror(
                "Ошибка", f"Файл winws.exe не найден!\n\nИщу здесь:\n{WINWS_EXE}",
            )
            return
        if self._is_proxy_enabled():
            self.disable_proxy()

        strategy_args = STRATEGIES.get(self.strategy_var.get())
        if strategy_args is None:
            messagebox.showerror(
                "Ошибка", f"Неизвестная стратегия: {self.strategy_var.get()}",
            )
            return

        self.save_strategy()
        self._kill_process("winws.exe")
        args = _resolve_strategy_args(strategy_args)
        try:
            subprocess.Popen(
                [str(WINWS_EXE), *args],
                cwd=str(BASE_DIR),
                creationflags=CREATE_NO_WINDOW,
            )
        except OSError as exc:
            messagebox.showerror("Ошибка", f"Не удалось запустить winws:\n{exc}")
            return
        if not self.is_searching:
            self._set_zapret_visual(True)

    def stop_zapret(self) -> None:
        self._kill_process("winws.exe")
        self._set_zapret_visual(False)

    def _toggle_zapret(self) -> None:
        if self.is_winws_running():
            self.stop_zapret()
        else:
            self.start_zapret()

    def _set_zapret_visual(self, running: bool) -> None:
        if running:
            self.status_lbl.config(text="ZAPRET: ВКЛ", fg=FG_ON)
            self.status_dot.config(fg=FG_ON)
            self.power_btn.config(
                text="ОСТАНОВИТЬ", bg=BG_SOFT, fg=FG,
                activebackground=BG_FIELD, activeforeground=FG,
            )
        else:
            self.status_lbl.config(text="ZAPRET: ВЫКЛ", fg=FG_MUTED)
            self.status_dot.config(fg=FG_OFF)
            self.power_btn.config(
                text="ЗАПУСТИТЬ", bg=ACCENT, fg="#000000",
                activebackground="#DDDDDD", activeforeground="#000000",
            )

    # ---------------------------------------------------------- TG Proxy ---- #
    def start_tg_proxy(self) -> None:
        if not TG_PROXY_EXE.exists():
            messagebox.showerror(
                "Ошибка", f"Файл TgWsProxy.exe не найден!\n\nИщу здесь:\n{TG_PROXY_EXE}",
            )
            return
        self.stop_tg_proxy()
        try:
            subprocess.Popen(
                [str(TG_PROXY_EXE)],
                cwd=str(BASE_DIR),
                creationflags=CREATE_NO_WINDOW,
            )
        except OSError as exc:
            messagebox.showerror("Ошибка", f"Не удалось запустить TgWsProxy:\n{exc}")
            return
        self.tg_status_lbl.config(text="TG ПРОКСИ: ВКЛ", fg=FG_ON)

    def stop_tg_proxy(self) -> None:
        self._kill_process("TgWsProxy.exe")
        self.tg_status_lbl.config(text="TG ПРОКСИ", fg=FG_MUTED)

    # ------------------------------------------------------------ Proxy ---- #
    def load_saved_proxy(self) -> None:
        try:
            self.proxy_entry.insert(0, PROXY_FILE.read_text(encoding="utf-8").strip())
        except OSError:
            pass

    @staticmethod
    def _set_windows_proxy(enable: bool, server: str = "") -> None:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_WRITE,
        ) as key:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1 if enable else 0)
            if enable and server:
                winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, server)
        ctypes.windll.wininet.InternetSetOptionW(0, 39, 0, 0)
        ctypes.windll.wininet.InternetSetOptionW(0, 37, 0, 0)

    @staticmethod
    def _is_proxy_enabled() -> bool:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                val, _ = winreg.QueryValueEx(key, "ProxyEnable")
                return val == 1
        except OSError:
            return False

    def enable_proxy(self) -> None:
        addr = self.proxy_entry.get().strip()
        _host, sep, port = addr.rpartition(":")
        if not sep or not port.isdigit() or not 0 < int(port) < 65536:
            messagebox.showwarning("Ошибка", "Введи прокси в формате IP:ПОРТ")
            return
        self.stop_zapret()
        try:
            PROXY_FILE.write_text(addr, encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Ошибка", f"Не удалось сохранить прокси:\n{exc}")
            return
        self._set_windows_proxy(True, addr)
        self.proxy_status_lbl.config(text="ПРОКСИ: ВКЛ", fg=FG_ON)

    def disable_proxy(self) -> None:
        self._set_windows_proxy(False)
        self.proxy_status_lbl.config(text="ПРОКСИ", fg=FG_MUTED)

    # ------------------------------------------------------------- Sites --- #
    def _ensure_default_domains(self) -> bool:
        """Дописывает недостающие домены. Возвращает True, если файл изменён."""
        current: list[str] = []
        if LIST_FILE.exists():
            try:
                current = [
                    line.strip().lower()
                    for line in LIST_FILE.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
            except OSError:
                return False
        current_set = set(current)
        missing = [d for d in DEFAULT_DOMAINS if d not in current_set]
        if not missing:
            return False
        try:
            with LIST_FILE.open("a", encoding="utf-8") as f:
                if current:
                    f.write("\n")
                f.write("\n".join(missing) + "\n")
        except OSError:
            return False
        return True

    def load_sites(self) -> None:
        self.listbox.delete(0, tk.END)
        try:
            lines = LIST_FILE.read_text(encoding="utf-8").splitlines()
        except OSError:
            return
        for line in lines:
            if line.strip():
                self.listbox.insert(tk.END, line.strip())

    def add_site(self) -> None:
        raw = self.site_entry.get().strip().lower()
        if not raw:
            return
        domain = raw.removeprefix("https://").removeprefix("http://").split("/", 1)[0]
        if not domain:
            self.site_entry.delete(0, tk.END)
            return
        existing = {self.listbox.get(i).lower() for i in range(self.listbox.size())}
        if domain not in existing:
            try:
                with LIST_FILE.open("a", encoding="utf-8") as f:
                    f.write(f"\n{domain}")
            except OSError as exc:
                messagebox.showerror("Ошибка", f"Не удалось записать файл:\n{exc}")
                return
            self.load_sites()
            if self.is_winws_running():
                self.start_zapret()
        self.site_entry.delete(0, tk.END)

    def delete_site(self) -> None:
        selected = self.listbox.curselection()
        if not selected:
            return
        target = self.listbox.get(selected[0])
        domains = [d for d in self.listbox.get(0, tk.END) if d != target]
        try:
            LIST_FILE.write_text("\n".join(domains) + "\n", encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Ошибка", f"Не удалось записать файл:\n{exc}")
            return
        self.load_sites()
        if self.is_winws_running():
            self.start_zapret()

    # ------------------------------------------------------------- Status -- #
    def check_status(self) -> None:
        processes = self._running_processes()

        if not self.is_searching:
            winws_on = "winws.exe" in processes
            if winws_on != (self.status_lbl.cget("text") == "ZAPRET: ВКЛ"):
                self._set_zapret_visual(winws_on)

        proxy_on = self._is_proxy_enabled()
        self.proxy_status_lbl.config(
            text="ПРОКСИ: ВКЛ" if proxy_on else "ПРОКСИ",
            fg=FG_ON if proxy_on else FG_MUTED,
        )

        tg_on = "tgwsproxy.exe" in processes
        self.tg_status_lbl.config(
            text="TG ПРОКСИ: ВКЛ" if tg_on else "TG ПРОКСИ",
            fg=FG_ON if tg_on else FG_MUTED,
        )

        self._status_after_id = self.root.after(3000, self.check_status)


def main() -> None:
    if not IS_WINDOWS:
        print("Zapret Launcher поддерживает только Windows.", file=sys.stderr)
        sys.exit(1)
    _ensure_admin_or_exit()
    root = tk.Tk()
    ZapretLauncher(root)
    root.mainloop()


if __name__ == "__main__":
    main()
