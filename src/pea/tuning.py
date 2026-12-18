"""系统调优（只读）：以预选开源项目的 tweak 知识为蓝本，读系统状态并给出建议。

硬约束（design.md 第 11 条「破坏写全禁」）：
- **只读**：本模块只读注册表、只读查询电源计划、只读列启动项；
- 不写任何注册表值、不改服务启动类型、不改电源计划、不调用任何调优工具的写操作；
- 输出里的建议只是文字，是否照做由用户决定。

知识来源（docs/tuning-oss-candidates.md 的「预选项」，全部 MIT / Apache-2.0）：
Win11Debloat、winutil、Sophia Script、GamingPCSetup、RemoveWindowsAI、simeononsecurity、
Bloatynosy、NVIDIA Profile Inspector、BCUninstaller、Dism++。
这里只借鉴它们的 tweak 思路与注册表位置事实，不复制代码。
"""

from __future__ import annotations

import os
import platform
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pea.toolkits.runner import ToolResult

try:  # pragma: no cover - 非 Windows 上 import 失败
    import winreg
except ImportError:  # pragma: no cover
    winreg = None

#: 注册表检查项允许的根键（显式映射；未知根键不会被悄悄当成 HKLM）。
_HIVES: frozenset[str] = frozenset({"HKLM", "HKCU"})

#: 审计结果的四种状态。
_STATUSES: frozenset[str] = frozenset({"ok", "differs", "unknown", "info"})

POLICY: dict[str, Any] = {
    "read_only": True,
    "writes_performed": False,
    "note": "PEA 只读检查并给出文字建议；不会写注册表、不会改服务/电源计划，也不会调用调优工具的写操作。",
}

SOURCES: dict[str, dict[str, str]] = {
    "win11debloat": {
        "repo": "Raphire/Win11Debloat",
        "url": "https://github.com/Raphire/Win11Debloat",
        "license": "MIT",
    },
    "winutil": {
        "repo": "ChrisTitusTech/winutil",
        "url": "https://github.com/ChrisTitusTech/winutil",
        "license": "MIT",
    },
    "sophia": {
        "repo": "farag2/Sophia-Script-for-Windows",
        "url": "https://github.com/farag2/Sophia-Script-for-Windows",
        "license": "MIT",
    },
    "removewindowsai": {
        "repo": "zoicware/RemoveWindowsAI",
        "url": "https://github.com/zoicware/RemoveWindowsAI",
        "license": "MIT",
    },
    "gamingpcsetup": {
        "repo": "djdallmann/GamingPCSetup",
        "url": "https://github.com/djdallmann/GamingPCSetup",
        "license": "MIT",
    },
    "simeononsecurity": {
        "repo": "simeononsecurity/Windows-Optimize-Harden-Debloat",
        "url": "https://github.com/simeononsecurity/Windows-Optimize-Harden-Debloat",
        "license": "MIT",
    },
    "bloatynosy": {
        "repo": "builtbybel/Bloatynosy",
        "url": "https://github.com/builtbybel/Bloatynosy",
        "license": "MIT",
    },
    "nvidiaprofileinspector": {
        "repo": "Orbmu2k/nvidiaProfileInspector",
        "url": "https://github.com/Orbmu2k/nvidiaProfileInspector",
        "license": "MIT",
    },
    "bcuninstaller": {
        "repo": "BCUninstaller/Bulk-Crap-Uninstaller",
        "url": "https://github.com/BCUninstaller/Bulk-Crap-Uninstaller",
        "license": "Apache-2.0",
    },
    "dismpp": {
        "repo": "Chuyu-Team/Dism-Multi-language",
        "url": "https://github.com/Chuyu-Team/Dism-Multi-language",
        "license": "MIT",
    },
}

CATEGORIES: dict[str, str] = {
    "gaming": "游戏相关",
    "visual": "界面效果",
    "system": "系统与启动",
    "services": "服务",
    "security": "安全",
}

Reader = Callable[[str, str, str], Any]


def sources_meta(ids: list[str] | tuple[str, ...] | None = None) -> list[dict[str, str]]:
    """知识来源的元数据（repo / url / license）。"""
    keys = list(SOURCES) if ids is None else list(ids)
    return [{"id": key, **SOURCES[key]} for key in keys if key in SOURCES]


# --------------------------------------------------------------------------- #
# 只读访问层
# --------------------------------------------------------------------------- #
def _hive(root: str) -> Any:
    """把检查项里的根键名映射为 winreg 句柄；非 Windows 或未知根键返回 None。"""
    if winreg is None or root not in _HIVES:
        return None
    if root == "HKCU":
        return winreg.HKEY_CURRENT_USER
    if root == "HKLM":
        return winreg.HKEY_LOCAL_MACHINE
    return None


def read_registry(root: str, path: str, name: str) -> Any:
    """只读读一个注册表值；根键/键/值不存在、无权限、非 Windows 一律返回 None。"""
    if winreg is None:
        return None
    hive = _hive(root)
    if hive is None:
        return None
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as key:
            value, _type = winreg.QueryValueEx(key, name)
            return value
    except OSError:
        return None


def _enum_values(root: str, path: str) -> list[str] | None:
    """只读列出一个键下的值名（用于 Run 键）。

    键不存在返回 []（该来源没有条目）；非 Windows、无权限或其他读取失败返回 None
    （读不到 ≠ 0 项）。
    """
    if winreg is None:
        return None
    hive = _hive(root)
    if hive is None:
        return None
    names: list[str] = []
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as key:
            index = 0
            while True:
                try:
                    name, _value, _type = winreg.EnumValue(key, index)
                except OSError:
                    break
                names.append(str(name))
                index += 1
    except FileNotFoundError:  # 键不存在：此来源没有条目
        return names
    except OSError:
        return None
    return names


_RUN_KEYS: tuple[tuple[str, str, str], ...] = (
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run", r"HKCU\Run"),
    ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", r"HKLM\Run"),
    (
        "HKLM",
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run",
        r"HKLM\WOW6432Node\Run",
    ),
)


def _startup_folders() -> tuple[str, ...]:
    folders: list[str] = []
    appdata = os.environ.get("APPDATA")
    programdata = os.environ.get("PROGRAMDATA")
    if appdata:
        folders.append(os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs\Startup"))
    if programdata:
        folders.append(os.path.join(programdata, r"Microsoft\Windows\Start Menu\Programs\Startup"))
    return tuple(folders)


def _startup_folder_files(folder: str) -> list[str] | None:
    """列出一个启动文件夹；文件夹不存在返回 []，其他读取失败返回 None。"""
    try:
        return [n for n in os.listdir(folder) if n.lower() != "desktop.ini"]
    except FileNotFoundError:
        return []
    except OSError:
        return None


def _decode_console(raw: bytes | None) -> str:
    """解码命令行输出：先严格 UTF-8（UTF-8 控制台代码页下的 powercfg 输出），再回退 mbcs。

    不能直接用 runner 的解码结果：它先按 mbcs 解，UTF-8 代码页下 powercfg 的中文
    方案名会被解成乱码（GUID 不受影响）。
    """
    if not raw:
        return ""
    for encoding in ("utf-8", "mbcs"):
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def _run(argv: list[str], *, timeout: float = 30.0) -> ToolResult:
    """只读命令执行器（本模块只用于 `powercfg /getactivescheme`）。

    返回与 pea.toolkits.runner.run 相同的 ToolResult，永不抛异常；差别是输出按
    UTF-8 优先解码（见 _decode_console）。另外 powercfg 优先解析到 System32 下的
    绝对路径，避免从当前目录/PATH 误调到同名程序。
    """
    command = list(argv)
    if command and command[0] == "powercfg":
        system_root = os.environ.get("SYSTEMROOT") or os.environ.get("WINDIR") or r"C:\Windows"
        candidate = os.path.join(system_root, "System32", "powercfg.exe")
        if os.path.isfile(candidate):
            command[0] = candidate
    try:
        completed = subprocess.run(command, capture_output=True, timeout=timeout, check=False)
    except FileNotFoundError:
        return ToolResult(argv, -1, "", "", error=f"找不到可执行文件：{argv[0]}")
    except subprocess.TimeoutExpired:
        return ToolResult(argv, -2, "", "", error=f"执行超时（{timeout}s）：{argv[0]}")
    except OSError as exc:
        return ToolResult(argv, -1, "", "", error=f"{type(exc).__name__}: {exc}")
    return ToolResult(
        argv=argv,
        returncode=completed.returncode,
        stdout=_decode_console(completed.stdout),
        stderr=_decode_console(completed.stderr),
    )


def _probe_power_plan() -> dict[str, Any]:
    """只读查询当前电源计划（powercfg /getactivescheme）。"""
    if os.name != "nt" or winreg is None:
        return {
            "status": "unknown",
            "observed": {},
            "display": "无法读取当前电源计划",
            "detail": "非 Windows：powercfg 不可用",
        }
    try:
        result = _run(["powercfg", "/getactivescheme"], timeout=5)
    except Exception as exc:  # pragma: no cover - 防御（测试可注入会抛错的 _run）
        return {
            "status": "unknown",
            "observed": {},
            "display": "无法运行 powercfg",
            "detail": f"{type(exc).__name__}: {exc}",
        }
    text = (result.stdout or "").strip()
    if not result.ok or not text:
        return {
            "status": "unknown",
            "observed": {},
            "display": "无法读取当前电源计划",
            "detail": result.error or (result.stderr or "").strip() or "powercfg 无输出",
        }
    match = re.search(
        r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\s*[\(（]([^\)）]+)[\)）]",
        text,
    )
    if match:
        observed = {"guid": match.group(1).lower(), "scheme": match.group(2).strip()}
        display = f"{observed['scheme']}（{observed['guid']}）"
    else:
        observed = {"raw": text}
        display = text
    return {
        "status": "info",
        "observed": observed,
        "display": display,
        "detail": "只读：powercfg /getactivescheme",
    }


def _probe_startup_entries() -> dict[str, Any]:
    """只读枚举自启动项：Run 键（HKCU / HKLM / WOW6432Node）+ 两个启动文件夹。"""
    if winreg is None:
        return {
            "status": "unknown",
            "observed": {},
            "display": "无法枚举开机自启动项",
            "detail": "非 Windows：无法只读枚举注册表 Run 键与启动文件夹。",
        }
    names: list[str] = []
    unreadable: list[str] = []
    for root, path, label in _RUN_KEYS:
        values = _enum_values(root, path)
        if values is None:
            unreadable.append(label)
            continue
        for name in values:
            names.append(f"{label}: {name}")
    folders = _startup_folders()
    for folder in folders:
        files = _startup_folder_files(folder)
        if files is None:
            unreadable.append(f"Startup 文件夹（{folder}）")
            continue
        for name in files:
            names.append(f"Startup 文件夹: {name}")
    attempted = len(_RUN_KEYS) + len(folders)
    if unreadable and len(unreadable) == attempted:
        return {
            "status": "unknown",
            "observed": {"unreadable_sources": unreadable},
            "display": "无法枚举开机自启动项",
            "detail": f"所有来源都读取失败：{'、'.join(unreadable)}",
        }
    observed: dict[str, Any] = {
        "count": len(names),
        "names": names[:50],
        "truncated": len(names) > 50,
    }
    display = f"{len(names)} 项开机自启动"
    detail = "只读枚举 Run 键与启动文件夹；是否禁用请在「任务管理器 → 启动应用」里自己决定。"
    if unreadable:
        observed["unreadable_sources"] = unreadable
        display += f"（{len(unreadable)} 个来源读不到，结果可能不完整）"
        detail = f"读取失败：{'、'.join(unreadable)}。" + detail
    return {
        "status": "info",
        "observed": observed,
        "display": display,
        "detail": detail,
    }


# --------------------------------------------------------------------------- #
# 检查项定义
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Register:
    root: str  # HKLM | HKCU
    path: str
    name: str
    expect: Any = None  # None = 仅信息（不做对错判断）
    meaning: tuple[tuple[Any, str], ...] = ()


@dataclass(frozen=True)
class Check:
    id: str
    category: str
    title: str
    why: str
    risk: str  # low | medium | high
    sources: tuple[str, ...]
    reads: tuple[Register, ...] = ()
    probe: Callable[[], dict[str, Any]] | None = None
    advice: str = ""
    note: str = ""


_SERVICE_START = ((0, "引导"), (1, "系统"), (2, "自动"), (3, "手动"), (4, "已禁用"))

CHECKS: tuple[Check, ...] = (
    # ---------------- gaming ----------------
    Check(
        id="game_mode",
        category="gaming",
        title="游戏模式（Game Mode）",
        why="让 Windows 在游戏时抑制部分后台活动并调整调度；多数游戏场景建议开启。",
        risk="low",
        sources=("gamingpcsetup", "win11debloat"),
        reads=(
            Register(
                "HKCU",
                r"Software\Microsoft\GameBar",
                "AutoGameModeEnabled",
                expect=1,
                meaning=((1, "开启"), (0, "关闭")),
            ),
        ),
        advice="在「设置 → 游戏 → 游戏模式」打开（AutoGameModeEnabled=1）。",
    ),
    Check(
        id="game_dvr",
        category="gaming",
        title="后台录制（Game DVR / App Capture）",
        why="Game Bar 后台录制会持续占用编码、CPU 与磁盘；Win11Debloat 明确提供关闭项。",
        risk="low",
        sources=("win11debloat", "winutil", "sophia"),
        reads=(
            Register(
                "HKCU",
                r"System\GameConfigStore",
                "GameDVR_Enabled",
                expect=0,
                meaning=((1, "开启"), (0, "关闭")),
            ),
            Register(
                "HKCU",
                r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
                "AppCaptureEnabled",
                expect=0,
                meaning=((1, "开启"), (0, "关闭")),
            ),
        ),
        advice="关闭 Xbox Game Bar 的后台录制（GameDVR_Enabled=0、AppCaptureEnabled=0）；也可在「设置 → 游戏 → 捕获」里关。",
    ),
    Check(
        id="hags",
        category="gaming",
        title="硬件加速 GPU 计划（HAGS）",
        why="让 GPU 直接管理显存提交；对支持的新显卡/驱动可能降低延迟。改后需要重启。",
        risk="low",
        sources=("gamingpcsetup",),
        reads=(
            Register(
                "HKLM",
                r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                "HwSchMode",
                expect=2,
                meaning=((1, "关闭"), (2, "开启")),
            ),
        ),
        advice="在「设置 → 系统 → 显示 → 图形 → 默认图形设置」打开「硬件加速 GPU 计划」（HwSchMode=2），重启后生效。",
        note="旧显卡/驱动上可能无收益；改后有问题可改回 1。",
    ),
    Check(
        id="mouse_acceleration",
        category="gaming",
        title="鼠标加速（提高指针精确度）",
        why="指针加速会让鼠标位移非线性；竞速/精细瞄准通常建议关闭（Win11Debloat 提供该选项）。",
        risk="low",
        sources=("win11debloat", "gamingpcsetup"),
        reads=(
            Register(
                "HKCU",
                r"Control Panel\Mouse",
                "MouseSpeed",
                expect="0",
                meaning=(("0", "关闭"), ("1", "开启")),
            ),
            # MouseSpeed=0 时系统不再应用指针加速，阈值不再影响手感：只展示，不参与判定。
            Register("HKCU", r"Control Panel\Mouse", "MouseThreshold1"),
            Register("HKCU", r"Control Panel\Mouse", "MouseThreshold2"),
        ),
        advice="「设置 → 蓝牙和其他设备 → 鼠标 → 其他鼠标设置 → 指针选项」取消勾选「提高指针精确度」；对应 MouseSpeed=0、MouseThreshold1=0、MouseThreshold2=0。",
    ),
    Check(
        id="network_throttling",
        category="gaming",
        title="MMCSS 网络节流（NetworkThrottlingIndex）",
        why="Windows 多媒体类调度（MMCSS）默认会对非多媒体程序的网络做节流；不少游戏调优会关闭它（0xFFFFFFFF）。",
        risk="medium",
        sources=("gamingpcsetup",),
        reads=(
            Register(
                "HKLM",
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                "NetworkThrottlingIndex",
                expect=4294967295,
                meaning=((4294967295, "已关闭节流（0xFFFFFFFF）"), (10, "默认节流（10）")),
            ),
        ),
        advice="可把 NetworkThrottlingIndex 设为 0xFFFFFFFF（DWORD），重启后生效。",
        note="有争议的 tweak：收益因机/因网络而异；建议一次只改一项并复测。",
    ),
    Check(
        id="power_plan",
        category="gaming",
        title="当前电源计划（Windows Power Plan）",
        why="电源计划决定 CPU 的频率/空闲行为；它是个人取舍（笔记本用平衡更省电），这里只报告不改。",
        risk="low",
        sources=("gamingpcsetup",),
        probe=_probe_power_plan,
        note="电源计划是取舍：笔记本拔电时建议平衡/节能；插电专注游戏可考虑高性能。PEA 不会切换。",
    ),
    # ---------------- visual ----------------
    Check(
        id="transparency",
        category="visual",
        title="透明效果（Transparency effects）",
        why="窗口透明/亚克力模糊需要额外合成开销；关闭可略减 GPU/CPU 占用。",
        risk="low",
        sources=("win11debloat", "winutil", "sophia"),
        reads=(
            Register(
                "HKCU",
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                "EnableTransparency",
                expect=0,
                meaning=((1, "开启"), (0, "关闭")),
            ),
        ),
        advice="「设置 → 个性化 → 颜色 → 透明效果」关闭（EnableTransparency=0）。",
    ),
    Check(
        id="visual_fx",
        category="visual",
        title="视觉效果（VisualFXSetting）",
        why="「调整为最佳性能」会关掉窗口动画、阴影等装饰，界面响应更干脆。",
        risk="low",
        sources=("win11debloat", "winutil", "sophia"),
        reads=(
            Register(
                "HKCU",
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
                "VisualFXSetting",
                expect=2,
                meaning=((0, "让 Windows 选择"), (1, "最佳外观"), (2, "最佳性能"), (3, "自定义")),
            ),
        ),
        advice="「系统属性 → 高级 → 性能 → 设置」选择「调整为最佳性能」（VisualFXSetting=2）。",
    ),
    Check(
        id="window_animations",
        category="visual",
        title="窗口最小化/最大化动画（MinAnimate）",
        why="窗口动画纯属界面效果；关闭后窗口切换更利落。",
        risk="low",
        sources=("win11debloat", "winutil"),
        reads=(
            Register(
                "HKCU",
                r"Control Panel\Desktop\WindowMetrics",
                "MinAnimate",
                expect="0",
                meaning=(("0", "关闭"), ("1", "开启")),
            ),
        ),
        advice='把 MinAnimate 设为 "0"（或在「性能选项 → 视觉效果」里关闭「最小化/最大化时动画」）。',
    ),
    # ---------------- system ----------------
    Check(
        id="background_apps",
        category="system",
        title="后台应用（Background Apps）",
        why="Win11Debloat 等提供关闭后台应用的选项，可减少常驻 UWP 活动。",
        risk="low",
        sources=("win11debloat", "winutil", "sophia"),
        reads=(
            Register(
                "HKCU",
                r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
                "GlobalUserDisabled",
                expect=1,
                meaning=((1, "已禁止后台应用"), (0, "允许后台应用")),
            ),
        ),
        advice="关闭「设置 → 应用 → 后台应用」总开关（GlobalUserDisabled=1）；部分应用的通知/提醒会失效。",
    ),
    Check(
        id="startup_entries",
        category="system",
        title="开机自启动项（Run 键 + 启动文件夹）",
        why="开机自启的常驻程序会占用启动时间与内存；先看清有多少、是谁，再决定禁用哪些。",
        risk="low",
        sources=("winutil", "sophia", "bloatynosy", "dismpp"),
        probe=_probe_startup_entries,
        note="只读枚举，不禁用任何项目；清理请在「任务管理器 → 启动应用」里自己操作。",
    ),
    # ---------------- services ----------------
    Check(
        id="sysmain_service",
        category="services",
        title="SysMain（Superfetch / 预读）服务",
        why="去臃肿脚本常建议在 SSD 上禁用它；收益争议大，这里只报告启动类型。",
        risk="medium",
        sources=("win11debloat", "simeononsecurity"),
        reads=(
            Register(
                "HKLM",
                r"SYSTEM\CurrentControlSet\Services\SysMain",
                "Start",
                meaning=_SERVICE_START,
            ),
        ),
        note="有争议：微软默认自动；SSD 上禁用只可能略减后台 IO，是否改由你决定。",
    ),
    Check(
        id="diagtrack_service",
        category="services",
        title="DiagTrack（连接用户体验和遥测）服务",
        why="遥测服务，去臃肿脚本的常见禁用项；对帧率通常没有可测收益。",
        risk="low",
        sources=("win11debloat", "winutil", "sophia", "simeononsecurity"),
        reads=(
            Register(
                "HKLM",
                r"SYSTEM\CurrentControlSet\Services\DiagTrack",
                "Start",
                meaning=_SERVICE_START,
            ),
        ),
        note="只报告启动类型；禁用遥测属隐私向取舍，不是帧率优化。",
    ),
    # ---------------- security ----------------
    Check(
        id="memory_integrity",
        category="security",
        title="内存完整性（HVCI / 基于虚拟化的安全）",
        why="虚拟化安全会带来一定 CPU 开销；一些游戏优化建议关闭它，但这是安全取舍。",
        risk="high",
        sources=("gamingpcsetup",),
        reads=(
            Register(
                "HKLM",
                r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity",
                "Enabled",
                meaning=((0, "关闭"), (1, "开启")),
            ),
        ),
        note="安全取舍：不建议为了游戏关闭内存完整性；PEA 只报告状态，不提供关闭建议。",
    ),
)


# --------------------------------------------------------------------------- #
# 目录与审计
# --------------------------------------------------------------------------- #
def _validate_category(category: str) -> None:
    if category != "all" and category not in CATEGORIES:
        raise ValueError(f"未知的 category：{category}（可选：all, {', '.join(CATEGORIES)}）")


def _check_public(check: Check) -> dict[str, Any]:
    return {
        "id": check.id,
        "category": check.category,
        "category_title": CATEGORIES.get(check.category, check.category),
        "title": check.title,
        "why": check.why,
        "risk": check.risk,
        "read_only": True,
        "sources": list(check.sources),
        "expected": {r.name: r.expect for r in check.reads if r.expect is not None} or None,
        "registry": [f"{r.root}\\{r.path}\\{r.name}" for r in check.reads],
        "advice": check.advice or None,
        "note": check.note or None,
    }


def catalog(category: str = "all") -> list[dict[str, Any]]:
    """列出内置检查项（不含任何实时读数）。"""
    _validate_category(category)
    return [_check_public(c) for c in CHECKS if category == "all" or c.category == category]


def _meaning_text(value: Any, meaning: tuple[tuple[Any, str], ...]) -> str:
    for candidate, text in meaning:
        if type(candidate) is type(value) and candidate == value:
            return text
    return str(value)


def _evaluate(check: Check, reader: Reader) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": check.id,
        "category": check.category,
        "title": check.title,
        "why": check.why,
        "risk": check.risk,
        "read_only": True,
        "sources": list(check.sources),
    }

    if check.probe is not None:
        try:
            probed = check.probe()
            if not isinstance(probed, dict):
                raise TypeError(f"probe 返回了 {type(probed).__name__}，期望 dict")
            status = probed.get("status", "info")
            if status not in _STATUSES:
                raise ValueError(f"probe 返回了未知状态：{status!r}")
        except Exception as exc:  # pragma: no cover - 防御
            probed = {
                "status": "unknown",
                "observed": {},
                "display": "探测失败",
                "detail": f"{type(exc).__name__}: {exc}",
            }
            status = "unknown"
        base.update(
            {
                "status": status,
                "observed": probed.get("observed", {}),
                "display": probed.get("display"),
                "detail": probed.get("detail"),
                "expected": None,
                "registry": [],
                "advice": (check.advice or None) if status == "differs" else None,
                "note": check.note or None,
            }
        )
        if status == "unknown":
            base["unknown_reason"] = probed.get("detail") or "探测失败"
        return base

    observed: dict[str, Any] = {}
    display: dict[str, str] = {}
    missing: list[str] = []
    read_errors: dict[str, str] = {}
    for reg in check.reads:
        try:
            value = reader(reg.root, reg.path, reg.name)
        except Exception as exc:  # 单个值读取异常 → 该项 unknown，不拖垮整次审计
            value = None
            read_errors[reg.name] = f"{type(exc).__name__}: {exc}"
        observed[reg.name] = value
        if value is None:
            missing.append(reg.name)
            display[reg.name] = "未读取到"
        else:
            display[reg.name] = _meaning_text(value, reg.meaning)

    expects = {r.name: r.expect for r in check.reads if r.expect is not None}
    base.update(
        {
            "observed": observed,
            "display": display,
            "expected": expects or None,
            "registry": [f"{r.root}\\{r.path}\\{r.name}" for r in check.reads],
            "detail": None,
            "note": check.note or None,
        }
    )
    if missing:
        base["status"] = "unknown"
        base["advice"] = None
        base["unknown_reason"] = (
            "读不到注册表值：" + "、".join(missing) + "（键/值不存在、无权限或非 Windows）"
        )
        if read_errors:
            base["unknown_reason"] += "；读取异常：" + "；".join(
                f"{name}: {error}" for name, error in read_errors.items()
            )
    elif expects:
        differs = any(observed[key] != value for key, value in expects.items())
        base["status"] = "differs" if differs else "ok"
        base["advice"] = (check.advice or None) if differs else None
    else:
        base["status"] = "info"
        base["advice"] = None
    return base


def audit(category: str = "all", *, reader: Reader = read_registry) -> dict[str, Any]:
    """只读审计。reader 可注入（测试用）。"""
    _validate_category(category)
    items = [_evaluate(c, reader) for c in CHECKS if category == "all" or c.category == category]
    summary = {"total": len(items), "ok": 0, "differs": 0, "unknown": 0, "info": 0}
    for item in items:
        summary[item["status"]] = summary.get(item["status"], 0) + 1
    used: list[str] = []
    for item in items:
        for source in item["sources"]:
            if source not in used:
                used.append(source)
    return {
        "platform": platform.platform(),
        "category": category,
        "read_only": True,
        "summary": summary,
        "checks": items,
        "sources": sources_meta(used),
        "policy": dict(POLICY),
    }
