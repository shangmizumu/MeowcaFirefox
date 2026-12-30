#!/usr/bin/env python3
"""MeowcaFirefox installer / uninstaller (Tkinter, per-monitor DPI aware).

Features
- Install / update the CSS theme into a chosen Firefox profile (chrome root files)
- Customise: colour scheme, extra backdrop blur, tint colour + opacity, scope of surfaces
- Uninstall restores a real pre-Meowca backup, including legacy renamed backups from
  earlier theme setups (userChrome.foxmica.css.bak / userContent.disabled.foxmica.bak)
- Silent CLI for scripts and tests:
    --silent --profile <dir> --install [--blur N --tint-color #RRGGBB --tint-alpha N
                                         --scheme light|dark --scopes a,b,c]
    --silent --profile <dir> --uninstall
"""

import copy
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

APP_NAME = "MeowcaFirefox"
VERSION = "0.2.1"

OWN_MARKER = "MeowcaFirefox 入口"
SETTINGS_FILE = "pure-mica-settings.json"
PREF_KEY = "toolkit.legacyUserProfileCustomizations.stylesheets"
USERJS_MARKER = "// MeowcaFirefox: enable userChrome.css (added by installer)"
THEME_FILES = ("pure-mica.css", "pure-mica-config.css", "pure-mica-options.css", SETTINGS_FILE)

# Legacy backup names left by earlier agents / manual backups (in restore priority order)
BACKUP_CANDIDATES = (
    "userChrome.css.meowca-backup",
    "userChrome.foxmica.css.bak",
    "userChrome.css.bak",
    "userChrome.css.backup",
    "userChrome.bak",
)
# Companion userContent backups that belong to userChrome.foxmica.css.bak
LEGACY_CONTENT_BACKUPS = (
    "userContent.disabled.foxmica.bak",
    "userContent.foxmica.css.bak",
    "userContent.css.bak",
)

SCOPES = (
    ("tabs", "标签栏（含垂直标签侧栏）"),
    ("urlbar", "地址栏与搜索框"),
    ("toolbars", "导航栏与扩展工具栏"),
    ("bookmarks", "书签栏"),
    ("sidebar", "侧栏面板"),
)

PALETTES = {
    "light": {
        "ink": "#15141a",
        "ink-muted": "#52525e",
        "panel": "#ffffff",
        "tab-selected": "rgb(255 255 255 / 60%)",
        "tab-ring": "rgb(0 0 0 / 8%)",
        "tab-hover": "rgb(255 255 255 / 32%)",
        "field-focus": "rgb(255 255 255 / 62%)",
    },
    "dark": {
        "ink": "#fbfbfe",
        "ink-muted": "#cfcfd8",
        "panel": "#2b2a33",
        "tab-selected": "rgb(255 255 255 / 12%)",
        "tab-ring": "rgb(255 255 255 / 10%)",
        "tab-hover": "rgb(255 255 255 / 8%)",
        "field-focus": "rgb(0 0 0 / 28%)",
    },
}


class InstallerError(Exception):
    pass


def default_settings():
    return {
        "scheme": "light",
        "blur": 0,
        "tint_color": "#ffffff",
        "tint_alpha": 0,
        "scopes": {key: True for key, _ in SCOPES},
    }


def normalize_settings(raw):
    cfg = default_settings()
    if not isinstance(raw, dict):
        return cfg
    if raw.get("scheme") in ("light", "dark"):
        cfg["scheme"] = raw["scheme"]
    try:
        cfg["blur"] = max(0, min(48, int(raw.get("blur", 0))))
    except (TypeError, ValueError):
        pass
    if isinstance(raw.get("tint_color"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", raw["tint_color"]):
        cfg["tint_color"] = raw["tint_color"].lower()
    try:
        cfg["tint_alpha"] = max(0, min(100, int(raw.get("tint_alpha", 0))))
    except (TypeError, ValueError):
        pass
    scopes = raw.get("scopes")
    if isinstance(scopes, dict):
        for key, _ in SCOPES:
            if key in scopes:
                cfg["scopes"][key] = bool(scopes[key])
    return cfg


# ---------------------------------------------------------------------------
# Resources / paths
# ---------------------------------------------------------------------------

def resource_dir():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def read_resource(relpath):
    path = resource_dir() / relpath
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InstallerError("缺少内嵌资源：%s (%s)" % (relpath, exc))


def read_text(path, default=""):
    try:
        return Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return default


def profiles_ini_path():
    appdata = os.environ.get("APPDATA", "")
    return Path(appdata) / "Mozilla" / "Firefox" / "profiles.ini"


def load_profiles():
    ini = profiles_ini_path()
    if not ini.is_file():
        return []
    root = ini.parent
    sections = []
    current = None
    for raw in read_text(ini).splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = {"_name": line[1:-1]}
            sections.append(current)
            continue
        if current is not None and "=" in line:
            key, value = line.split("=", 1)
            current[key.strip()] = value.strip()

    def resolve(path, is_relative):
        path = path.replace("/", "\\")
        if is_relative or not os.path.isabs(path):
            return os.path.normpath(os.path.join(root, path))
        return os.path.normpath(path)

    default_path = None
    for sec in sections:
        name = sec["_name"].lower()
        if name.startswith("install") and sec.get("Default"):
            default_path = resolve(sec["Default"], True)
        elif name.startswith("profile") and sec.get("Default") == "1" and sec.get("Path"):
            default_path = resolve(sec["Path"], sec.get("IsRelative", "1") == "1")

    profiles = []
    for sec in sections:
        if not sec["_name"].lower().startswith("profile") or not sec.get("Path"):
            continue
        path = resolve(sec["Path"], sec.get("IsRelative", "1") == "1")
        profiles.append({
            "name": sec.get("Name") or sec["Path"],
            "path": path,
            "default": default_path is not None and os.path.normcase(path) == os.path.normcase(default_path),
        })
    return profiles


def is_firefox_running():
    if sys.platform != "win32":
        return False
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq firefox.exe", "/NH"],
            capture_output=True, text=True, timeout=5, creationflags=flags,
        )
        return "firefox.exe" in (out.stdout or "").lower()
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Core install / uninstall logic
# ---------------------------------------------------------------------------

def is_meowca_entry(text):
    lowered = text.lower()
    return OWN_MARKER in text or "meowcafirefox" in lowered or "pure-mica.css" in lowered


def render_config(template, cfg):
    palette = PALETTES[cfg["scheme"]]
    values = {
        "color-scheme": cfg["scheme"],
        "ink": palette["ink"],
        "ink-muted": palette["ink-muted"],
        "panel": palette["panel"],
        "tab-selected": palette["tab-selected"],
        "tab-ring": palette["tab-ring"],
        "tab-hover": palette["tab-hover"],
        "field-focus": palette["field-focus"],
        "tint-color": cfg["tint_color"],
        "tint-alpha": "%d%%" % cfg["tint_alpha"],
        "backdrop-filter": "none" if cfg["blur"] <= 0 else "blur(%dpx)" % cfg["blur"],
    }
    text = template
    for key, value in values.items():
        pattern = re.compile(r"(--pm-" + re.escape(key) + r":)[^;]*;")
        text = pattern.sub(lambda m, v=value: m.group(1) + " " + v + ";", text, count=1)
    return text


def render_options(scopes):
    header = (
        "/* ==========================================================================\n"
        "   MeowcaFirefox —— 作用域覆盖规则（由安装程序生成）\n"
        "   未勾选的作用域在这里恢复为不透明中性底色；全部启用时无覆盖规则。\n"
        "   ========================================================================== */\n"
    )
    blocks = []
    if not scopes.get("tabs", True):
        blocks.append(
            "@media (-moz-platform: windows) {\n"
            "  :root:root:root #TabsToolbar,\n"
            "  :root:root:root #tabbrowser-tabs,\n"
            "  :root:root:root #titlebar,\n"
            "  :root:root:root #sidebar-main {\n"
            "    background-color: var(--lwt-accent-color, var(--pm-panel)) !important;\n"
            "    background-image: none !important;\n"
            "    backdrop-filter: none !important;\n"
            "  }\n"
            "}\n"
        )
    if not scopes.get("urlbar", True):
        blocks.append(
            ":root:root:root #urlbar:not([open]) > .urlbar-background,\n"
            ":root:root:root #urlbar:not([open]) > #urlbar-background,\n"
            ":root:root:root #searchbar-new:not([open]) > .urlbar-background,\n"
            ":root:root:root #searchbar-new:not([open]) > #urlbar-background {\n"
            "  background-color: var(--pm-panel) !important;\n"
            "  box-shadow: none !important;\n"
            "}\n"
            ":root:root:root #urlbar[focused]:not([open]) > .urlbar-background,\n"
            ":root:root:root #urlbar[focused]:not([open]) > #urlbar-background,\n"
            ":root:root:root #searchbar-new:is([focused], :focus-within):not([open]) > .urlbar-background,\n"
            ":root:root:root #searchbar-new:is([focused], :focus-within):not([open]) > #urlbar-background,\n"
            ":root:root:root #searchbar:focus-within {\n"
            "  background-color: var(--pm-panel) !important;\n"
            "}\n"
            ":root:root:root #searchbar {\n"
            "  background-color: var(--pm-panel) !important;\n"
            "}\n"
        )
    if not scopes.get("toolbars", True):
        blocks.append(
            "@media (-moz-platform: windows) {\n"
            "  :root:root:root #nav-bar {\n"
            "    background-color: var(--lwt-accent-color, var(--pm-panel)) !important;\n"
            "    background-image: none !important;\n"
            "    backdrop-filter: none !important;\n"
            "  }\n"
            "}\n"
        )
    if not scopes.get("bookmarks", True):
        blocks.append(
            "@media (-moz-platform: windows) {\n"
            "  :root:root:root #PersonalToolbar {\n"
            "    background-color: var(--lwt-accent-color, var(--pm-panel)) !important;\n"
            "    background-image: none !important;\n"
            "    backdrop-filter: none !important;\n"
            "  }\n"
            "}\n"
        )
    if not scopes.get("sidebar", True):
        blocks.append(
            "@media (-moz-platform: windows) {\n"
            "  :root:root:root #sidebar-box {\n"
            "    background-color: var(--pm-panel) !important;\n"
            "    background-image: none !important;\n"
            "    backdrop-filter: none !important;\n"
            "  }\n"
            "}\n"
        )
    body = "\n".join(blocks) if blocks else "/* 所有界面区域均已启用，无需覆盖规则。 */\n"
    return header + body


def ensure_user_js(profile_dir):
    user_js = Path(profile_dir) / "user.js"
    existing = read_text(user_js)
    if PREF_KEY in existing:
        return False
    block = USERJS_MARKER + "\n" + 'user_pref("' + PREF_KEY + '", true);\n'
    prefix = ""
    if existing and not existing.endswith("\n"):
        existing += "\r\n"
    user_js.write_text(existing + prefix + block, encoding="utf-8", newline="")
    return True


def remove_user_js(profile_dir):
    user_js = Path(profile_dir) / "user.js"
    if not user_js.is_file():
        return False
    lines = read_text(user_js).splitlines()
    kept = []
    removed = False
    skip_next = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("// MeowcaFirefox:"):
            skip_next = True
            removed = True
            continue
        if skip_next and PREF_KEY in stripped:
            skip_next = False
            continue
        skip_next = False
        kept.append(line)
    if not removed:
        return False
    if all(not line.strip() for line in kept):
        user_js.unlink()
    else:
        user_js.write_text("\n".join(kept) + "\n", encoding="utf-8", newline="")
    return True


def load_settings(profile_dir):
    path = Path(profile_dir) / "chrome" / SETTINGS_FILE
    if not path.is_file():
        return None
    try:
        return normalize_settings(json.loads(read_text(path)))
    except (ValueError, TypeError):
        return None


def install(profile_dir, cfg):
    profile = Path(profile_dir)
    if not profile_dir or not profile.is_dir():
        raise InstallerError("未找到 Firefox 配置文件目录：%s" % profile_dir)
    chrome = profile / "chrome"
    chrome.mkdir(parents=True, exist_ok=True)

    entry = chrome / "userChrome.css"
    backup = chrome / "userChrome.css.meowca-backup"
    backup_created = False
    if entry.is_file():
        old = read_text(entry)
        if OWN_MARKER not in old and not backup.exists():
            shutil.copy2(entry, backup)
            backup_created = True

    # Remove the subfolder layout used by installer 0.1.0, if present.
    old_dir = chrome / "meowca"
    if old_dir.is_dir():
        old_theme = read_text(old_dir / "pure-mica.css")
        if "MeowcaFirefox" in old_theme:
            shutil.rmtree(old_dir, ignore_errors=True)

    config_template = read_resource("chrome/pure-mica-config.css")
    (chrome / "pure-mica-config.css").write_text(render_config(config_template, cfg), encoding="utf-8", newline="")
    (chrome / "pure-mica-options.css").write_text(render_options(cfg["scopes"]), encoding="utf-8", newline="")
    (chrome / "pure-mica.css").write_text(read_resource("chrome/pure-mica.css"), encoding="utf-8", newline="")
    entry.write_text(read_resource("chrome/userChrome.css"), encoding="utf-8", newline="")

    stored = dict(cfg)
    stored["version"] = VERSION
    stored["installed_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (chrome / SETTINGS_FILE).write_text(json.dumps(stored, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")

    pref_added = ensure_user_js(profile)

    lines = ["主题已安装到：", str(profile), "", "请完全关闭并重新启动 Firefox 使主题生效。"]
    if backup_created:
        lines.append("原有的 userChrome.css 已备份为 userChrome.css.meowca-backup。")
    if pref_added:
        lines.append("已在 user.js 中开启 toolkit.legacyUserProfileCustomizations.stylesheets。")
    return "\n".join(lines), {"backup_created": backup_created, "pref_added": pref_added}


def find_restorable_backup(chrome):
    for name in BACKUP_CANDIDATES:
        candidate = chrome / name
        if candidate.is_file() and not is_meowca_entry(read_text(candidate)):
            return candidate, name
    return None, None


def uninstall(profile_dir):
    profile = Path(profile_dir)
    if not profile_dir or not profile.is_dir():
        raise InstallerError("未找到 Firefox 配置文件目录：%s" % profile_dir)
    chrome = profile / "chrome"
    entry = chrome / "userChrome.css"
    our_backup = chrome / "userChrome.css.meowca-backup"

    removed_any = False
    for name in THEME_FILES:
        target = chrome / name
        if target.exists():
            target.unlink()
            removed_any = True
    old_dir = chrome / "meowca"
    if old_dir.is_dir():
        shutil.rmtree(old_dir, ignore_errors=True)
        removed_any = True

    restored_from = None
    restored_content = None
    restored_companion = None

    if entry.is_file() and OWN_MARKER in read_text(entry):
        entry.unlink()
        removed_any = True
        candidate, name = find_restorable_backup(chrome)
        if candidate is not None:
            # Drop our own backup if it only held an old Meowca entry and a real older backup exists.
            if our_backup.is_file() and our_backup != candidate and is_meowca_entry(read_text(our_backup)):
                our_backup.unlink()
            shutil.move(str(candidate), str(entry))
            restored_from = name
            if name == "userChrome.foxmica.css.bak" and not (chrome / "userContent.css").exists():
                for uc_name in LEGACY_CONTENT_BACKUPS:
                    uc = chrome / uc_name
                    if uc.is_file():
                        shutil.move(str(uc), str(chrome / "userContent.css"))
                        restored_companion = uc_name
                        break
    elif our_backup.is_file() and entry.is_file() and not is_meowca_entry(read_text(entry)) and not removed_any:
        # Nothing of ours is installed; leave user files untouched.
        pass

    pref_removed = remove_user_js(profile)

    lines = []
    if removed_any:
        lines.append("MeowcaFirefox 主题文件已移除。")
        if restored_from:
            lines.append("已恢复原有界面文件：%s → userChrome.css" % restored_from)
            if restored_from == "userChrome.foxmica.css.bak":
                lines.append("旧版 FoxMica 备份使用非标准命名，已自动识别并恢复。")
            if restored_companion:
                lines.append("同时恢复：%s → userContent.css" % restored_companion)
        elif entry.is_file():
            lines.append("当前的 userChrome.css 不是本安装程序生成的，已保留不动。")
        else:
            lines.append("未找到可恢复的旧版备份，已移除主题入口（当前没有 userChrome.css）。")
        if pref_removed:
            lines.append("已从 user.js 移除安装程序写入的首选项行。")
        lines.append("请重启 Firefox 查看恢复后的界面。")
    else:
        lines.append("未在该配置文件中检测到 MeowcaFirefox 安装。")
    return "\n".join(lines), {
        "removed": removed_any,
        "restored_from": restored_from,
        "restored_companion": restored_companion,
        "pref_removed": pref_removed,
    }


# ---------------------------------------------------------------------------
# Silent CLI
# ---------------------------------------------------------------------------

def parse_silent_args(argv):
    cfg = default_settings()
    profile = None
    op = None
    i = 0

    def need_value(idx):
        if idx + 1 >= len(argv):
            raise InstallerError("参数缺少取值：%s" % argv[idx])
        return argv[idx + 1]

    while i < len(argv):
        arg = argv[i]
        if arg == "--silent":
            pass
        elif arg in ("--install", "--uninstall"):
            op = arg[2:]
        elif arg == "--profile":
            profile = need_value(i)
            i += 1
        elif arg.startswith("--profile="):
            profile = arg.split("=", 1)[1]
        elif arg == "--blur":
            cfg["blur"] = int(need_value(i))
            i += 1
        elif arg == "--tint-color":
            cfg["tint_color"] = need_value(i)
            i += 1
        elif arg == "--tint-alpha":
            cfg["tint_alpha"] = int(need_value(i))
            i += 1
        elif arg == "--scheme":
            cfg["scheme"] = need_value(i)
            i += 1
        elif arg == "--scopes":
            wanted = [s.strip() for s in need_value(i).split(",") if s.strip()]
            cfg["scopes"] = {key: (key in wanted) for key, _ in SCOPES}
            i += 1
        else:
            raise InstallerError("未知参数：%s" % arg)
        i += 1
    return op, profile, normalize_settings(cfg)


def run_silent(argv):
    try:
        op, profile, cfg = parse_silent_args(argv)
        if op not in ("install", "uninstall") or not profile:
            return 2
        if op == "install":
            install(profile, cfg)
        else:
            uninstall(profile)
        return 0
    except Exception as exc:  # noqa: BLE001 - silent mode reports via exit code
        if sys.stdout:
            try:
                print("error:", exc, file=sys.stderr)
            except Exception:
                pass
        return 1


# ---------------------------------------------------------------------------
# Tkinter GUI
# ---------------------------------------------------------------------------

def enable_dpi_awareness():
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def system_dpi():
    if sys.platform == "win32":
        try:
            import ctypes
            hdc = ctypes.windll.user32.GetDC(0)
            dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
            ctypes.windll.user32.ReleaseDC(0, hdc)
            if dpi and dpi > 0:
                return int(dpi)
        except Exception:
            pass
    return 96


class InstallerApp:
    BG = "#ffffff"
    CARD = "#f3f6fb"
    BORDER = "#dde5ef"
    TEXT = "#17202a"
    MUTED = "#5b6472"
    ACCENT = "#0f766e"
    ACCENT_HOVER = "#0b5d57"

    def __init__(self, root):
        import tkinter as tk
        from tkinter import colorchooser, messagebox, ttk

        self.tk = tk
        self.messagebox = messagebox
        self.colorchooser = colorchooser
        self.root = root
        self.dpi = system_dpi()
        self.scale = max(1.0, self.dpi / 96.0)
        root.tk.call("tk", "scaling", self.dpi / 72.0)
        root.title("MeowcaFirefox 安装程序")
        root.configure(bg=self.BG)
        root.resizable(False, False)

        def px(n):
            return max(1, int(round(n * self.scale)))

        self.px = px
        self.base_font = ("Microsoft YaHei UI", 10)
        self.small_font = ("Microsoft YaHei UI", 9)
        self.bold_font = ("Microsoft YaHei UI", 10, "bold")
        self.title_font = ("Microsoft YaHei UI", 17, "bold")

        self._init_style()
        self.profiles = []
        self._vars = {}
        self._build_ui()
        self._load_profiles_into_ui()

        root.update_idletasks()
        width = px(720)
        height = root.winfo_reqheight()
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 3)
        root.geometry("%dx%d+%d+%d" % (width, height, x, y))

    # ---- styling ---------------------------------------------------------
    def _init_style(self):
        from tkinter import ttk
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        bg, card, text, muted, accent = self.CARD, self.CARD, self.TEXT, self.MUTED, self.ACCENT
        style.configure("Card.TLabel", background=card, foreground=text, font=self.base_font)
        style.configure("Muted.TLabel", background=card, foreground=muted, font=self.small_font)
        style.configure("Section.TLabel", background=card, foreground=text, font=self.bold_font)
        style.configure("Title.TLabel", background=self.BG, foreground=text, font=self.title_font)
        style.configure("Sub.TLabel", background=self.BG, foreground=muted, font=self.small_font)
        style.configure("Card.TFrame", background=card)
        style.configure("Card.TRadiobutton", background=card, foreground=text, font=self.base_font)
        style.map("Card.TRadiobutton", background=[("active", card)])
        style.configure("Card.TCheckbutton", background=card, foreground=text, font=self.base_font)
        style.map("Card.TCheckbutton", background=[("active", card)])
        style.configure("Card.TCombobox", fieldbackground="#ffffff", background="#ffffff", foreground=text, arrowcolor=text)
        style.configure("Accent.TButton", background=accent, foreground="#ffffff", bordercolor=accent,
                        focusthickness=0, font=self.bold_font, padding=(self.px(18), self.px(9)))
        style.map("Accent.TButton",
                  background=[("active", self.ACCENT_HOVER), ("disabled", "#a9c6c3")],
                  foreground=[("disabled", "#ffffff")])
        style.configure("Secondary.TButton", background="#e8eef6", foreground=text, bordercolor="#d4dfeb",
                        focusthickness=0, font=self.base_font, padding=(self.px(16), self.px(9)))
        style.map("Secondary.TButton", background=[("active", "#dbe5f0")])

    # ---- UI --------------------------------------------------------------
    def _card(self, parent):
        return self.tk.Frame(parent, bg=self.CARD, highlightbackground=self.BORDER, highlightthickness=1)

    def _build_ui(self):
        from tkinter import ttk
        tk = self.tk
        px = self.px
        outer = tk.Frame(self.root, bg=self.BG)
        outer.pack(fill="both", expand=True, padx=px(22), pady=px(18))

        # Header
        header = tk.Frame(outer, bg=self.BG)
        header.pack(fill="x", pady=(0, px(14)))
        logo = tk.Canvas(header, width=px(46), height=px(46), bg=self.BG, highlightthickness=0)
        logo.pack(side="left")
        logo.create_oval(0, 0, px(46), px(46), fill="#e3f1ef", outline="")
        logo.create_text(px(23), px(23), text="M", fill=self.ACCENT, font=("Segoe UI", 16, "bold"))
        titles = tk.Frame(header, bg=self.BG)
        titles.pack(side="left", padx=(px(12), 0))
        ttk.Label(titles, text="MeowcaFirefox", style="Title.TLabel").pack(anchor="w")
        ttk.Label(titles, text="让 Firefox 原生界面透出 Windows 11 Mica 磨砂背景", style="Sub.TLabel").pack(anchor="w")
        ttk.Label(header, text="v" + VERSION, style="Sub.TLabel").pack(side="right", anchor="n")

        # Profile card
        profile_card = self._card(outer)
        profile_card.pack(fill="x", pady=(0, px(12)))
        inner = tk.Frame(profile_card, bg=self.CARD)
        inner.pack(fill="x", padx=px(16), pady=px(12))
        ttk.Label(inner, text="Firefox 配置文件（Profile）", style="Section.TLabel").pack(anchor="w")
        self.profile_box = ttk.Combobox(inner, state="readonly", style="Card.TCombobox", font=self.base_font)
        self.profile_box.pack(fill="x", pady=(px(6), px(4)))
        self.profile_hint = ttk.Label(inner, text="", style="Muted.TLabel")
        self.profile_hint.pack(anchor="w")

        # Appearance card
        look_card = self._card(outer)
        look_card.pack(fill="x", pady=(0, px(12)))
        look = tk.Frame(look_card, bg=self.CARD)
        look.pack(fill="x", padx=px(16), pady=px(12))
        ttk.Label(look, text="外观自定义", style="Section.TLabel").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, px(8)))
        look.columnconfigure(1, weight=1)

        self.scheme_var = tk.StringVar(value="light")
        ttk.Label(look, text="明暗方案", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=px(4))
        scheme_box = tk.Frame(look, bg=self.CARD)
        scheme_box.grid(row=1, column=1, columnspan=3, sticky="w", pady=px(4))
        ttk.Radiobutton(scheme_box, text="浅色 Mica", variable=self.scheme_var, value="light",
                        style="Card.TRadiobutton").pack(side="left", padx=(0, px(16)))
        ttk.Radiobutton(scheme_box, text="深色 Mica", variable=self.scheme_var, value="dark",
                        style="Card.TRadiobutton").pack(side="left")

        self.blur_var = tk.IntVar(value=0)
        self.blur_label = ttk.Label(look, text="", style="Card.TLabel")
        ttk.Label(look, text="模糊度", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=px(4))
        self.blur_scale = tk.Scale(look, from_=0, to=40, orient="horizontal", variable=self.blur_var,
                                   showvalue=0, command=lambda _v: self._update_blur_label(),
                                   bg="#6f9fce", troughcolor="#cfe0f2", activebackground="#3f74ad",
                                   highlightthickness=0, bd=0, sliderrelief="flat", sliderlength=px(18),
                                   length=px(260), width=px(14))
        self.blur_scale.grid(row=2, column=1, sticky="ew", pady=px(4))
        self.blur_label.grid(row=2, column=2, sticky="w", padx=(px(10), 0))

        self.tint_color = "#ffffff"
        ttk.Label(look, text="底色", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=px(4))
        tint_row = tk.Frame(look, bg=self.CARD)
        tint_row.grid(row=3, column=1, columnspan=2, sticky="w", pady=px(4))
        self.color_button = tk.Button(tint_row, text="", width=10, relief="flat", bd=0, cursor="hand2",
                                      font=self.small_font, command=self._pick_color)
        self.color_button.pack(side="left")

        self.alpha_var = tk.IntVar(value=0)
        self.alpha_label = ttk.Label(look, text="", style="Card.TLabel")
        ttk.Label(look, text="底色不透明度", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=px(4))
        self.alpha_scale = tk.Scale(look, from_=0, to=100, orient="horizontal", variable=self.alpha_var,
                                    showvalue=0, command=lambda _v: self._update_alpha_label(),
                                    bg="#6f9fce", troughcolor="#cfe0f2", activebackground="#3f74ad",
                                    highlightthickness=0, bd=0, sliderrelief="flat", sliderlength=px(18),
                                    length=px(260), width=px(14))
        self.alpha_scale.grid(row=4, column=1, sticky="ew", pady=px(4))
        self.alpha_label.grid(row=4, column=2, sticky="w", padx=(px(10), 0))
        ttk.Label(look, text="模糊度 0 表示只使用系统 Mica；底色不透明度 0% 表示不额外叠色。",
                  style="Muted.TLabel").grid(row=5, column=0, columnspan=4, sticky="w", pady=(px(4), 0))

        # Scope card
        scope_card = self._card(outer)
        scope_card.pack(fill="x", pady=(0, px(12)))
        scope = tk.Frame(scope_card, bg=self.CARD)
        scope.pack(fill="x", padx=px(16), pady=px(12))
        ttk.Label(scope, text="作用域", style="Section.TLabel").pack(anchor="w")
        ttk.Label(scope, text="勾选表示该区域透出 Mica；取消勾选则保持不透明外观。",
                  style="Muted.TLabel").pack(anchor="w", pady=(px(2), px(6)))
        grid = tk.Frame(scope, bg=self.CARD)
        grid.pack(fill="x")
        self.scope_vars = {}
        for idx, (key, label) in enumerate(SCOPES):
            var = tk.BooleanVar(value=True)
            self.scope_vars[key] = var
            ttk.Checkbutton(grid, text=label, variable=var, style="Card.TCheckbutton").grid(
                row=idx // 2, column=idx % 2, sticky="w", padx=(0, px(24)), pady=px(2))

        # Actions card
        action_card = self._card(outer)
        action_card.pack(fill="x")
        actions = tk.Frame(action_card, bg=self.CARD)
        actions.pack(fill="x", padx=px(16), pady=px(14))
        buttons = tk.Frame(actions, bg=self.CARD)
        buttons.pack(anchor="w")
        self.install_button = ttk.Button(buttons, text="安装 / 更新主题", style="Accent.TButton", command=self._on_install)
        self.install_button.pack(side="left")
        self.uninstall_button = ttk.Button(buttons, text="卸载并恢复", style="Secondary.TButton", command=self._on_uninstall)
        self.uninstall_button.pack(side="left", padx=(px(10), 0))
        self.status_label = ttk.Label(actions, text="请先完全关闭 Firefox。", style="Muted.TLabel",
                                      wraplength=px(650), justify="left")
        self.status_label.pack(anchor="w", pady=(px(10), 0))

        ttk.Label(outer, text="仅复制 CSS 到本机 Firefox 配置目录，不联网、不写注册表、不收集数据。",
                  style="Sub.TLabel").pack(anchor="w", pady=(px(10), 0))

        self._update_blur_label()
        self._update_alpha_label()
        self._update_color_button()

    # ---- helpers ---------------------------------------------------------
    def _update_blur_label(self):
        value = int(self.blur_var.get())
        self.blur_label.configure(text="关闭（仅系统 Mica）" if value <= 0 else "%d px" % value)

    def _update_alpha_label(self):
        self.alpha_label.configure(text="%d%%" % int(self.alpha_var.get()))

    def _update_color_button(self):
        color = self.tint_color
        r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
        fg = "#ffffff" if (0.299 * r + 0.587 * g + 0.114 * b) < 150 else "#17202a"
        self.color_button.configure(text=color, bg=color, activebackground=color, fg=fg)

    def _pick_color(self):
        result = self.colorchooser.askcolor(color=self.tint_color, title="选择底色")
        if result and result[1]:
            self.tint_color = result[1].lower()
            self._update_color_button()

    def _load_profiles_into_ui(self):
        self.profiles = load_profiles()
        self.profile_box["values"] = ["%s  —  %s" % (p["name"], p["path"]) for p in self.profiles]
        if not self.profiles:
            self.profile_box.set("")
            self.profile_box.configure(state="disabled")
            self.install_button.configure(state="disabled")
            self.uninstall_button.configure(state="disabled")
            self.status_label.configure(
                text="未找到 Firefox 配置文件（%s）。请先运行一次 Firefox。" % profiles_ini_path())
            return
        selected = None
        for idx, p in enumerate(self.profiles):
            if (Path(p["path"]) / "chrome" / SETTINGS_FILE).is_file():
                selected = idx
                break
        if selected is None:
            for idx, p in enumerate(self.profiles):
                if p["default"]:
                    selected = idx
                    break
        if selected is None:
            selected = 0
        self.profile_box.current(selected)
        self.profile_box.bind("<<ComboboxSelected>>", self._on_profile_selected)
        self._apply_settings_to_ui(load_settings(self.profiles[selected]["path"]) or default_settings())
        self.profile_hint.configure(text="已检测到 %d 个配置文件。" % len(self.profiles))

    def _on_profile_selected(self, _event=None):
        idx = self.profile_box.current()
        if 0 <= idx < len(self.profiles):
            self._apply_settings_to_ui(load_settings(self.profiles[idx]["path"]) or default_settings())

    def _apply_settings_to_ui(self, cfg):
        cfg = normalize_settings(cfg)
        self.scheme_var.set(cfg["scheme"])
        self.blur_var.set(cfg["blur"])
        self.alpha_var.set(cfg["tint_alpha"])
        self.tint_color = cfg["tint_color"]
        for key, var in self.scope_vars.items():
            var.set(bool(cfg["scopes"].get(key, True)))
        self._update_blur_label()
        self._update_alpha_label()
        self._update_color_button()

    def _collect_settings(self):
        return normalize_settings({
            "scheme": self.scheme_var.get(),
            "blur": int(self.blur_var.get()),
            "tint_color": self.tint_color,
            "tint_alpha": int(self.alpha_var.get()),
            "scopes": {key: bool(var.get()) for key, var in self.scope_vars.items()},
        })

    def _selected_profile(self):
        idx = self.profile_box.current()
        if 0 <= idx < len(self.profiles):
            return self.profiles[idx]["path"]
        return None

    # ---- actions ---------------------------------------------------------
    def _on_install(self):
        profile = self._selected_profile()
        if not profile:
            return
        if is_firefox_running():
            self.messagebox.showwarning("MeowcaFirefox", "请先完全关闭 Firefox，然后再点击“安装 / 更新主题”。", parent=self.root)
            return
        if not self.messagebox.askokcancel(
                "MeowcaFirefox",
                "将把主题安装 / 更新到：\n%s\n\n已有的 userChrome.css 会自动备份。继续吗？" % profile,
                parent=self.root):
            return
        try:
            message, _info = install(profile, self._collect_settings())
            self.status_label.configure(text="安装完成，重启 Firefox 后生效。")
            self.messagebox.showinfo("MeowcaFirefox", message, parent=self.root)
        except Exception as exc:  # noqa: BLE001
            self.status_label.configure(text="安装失败：%s" % exc)
            self.messagebox.showerror("MeowcaFirefox", "安装失败：\n%s" % exc, parent=self.root)

    def _on_uninstall(self):
        profile = self._selected_profile()
        if not profile:
            return
        if is_firefox_running():
            self.messagebox.showwarning("MeowcaFirefox", "请先完全关闭 Firefox，然后再点击“卸载并恢复”。", parent=self.root)
            return
        if not self.messagebox.askokcancel(
                "MeowcaFirefox",
                "将从以下配置文件移除 MeowcaFirefox：\n%s\n\n会自动恢复可用的旧版备份（包括旧命名的 FoxMica 备份）。继续吗？" % profile,
                parent=self.root):
            return
        try:
            message, _info = uninstall(profile)
            self.status_label.configure(text="卸载完成，重启 Firefox 后生效。")
            self.messagebox.showinfo("MeowcaFirefox", message, parent=self.root)
        except Exception as exc:  # noqa: BLE001
            self.status_label.configure(text="卸载失败：%s" % exc)
            self.messagebox.showerror("MeowcaFirefox", "卸载失败：\n%s" % exc, parent=self.root)


def main():
    argv = sys.argv[1:]
    if "--silent" in argv:
        sys.exit(run_silent(argv))
    if "--version" in argv:
        print(VERSION)
        return

    import tkinter as tk
    enable_dpi_awareness()
    root = tk.Tk()
    InstallerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
