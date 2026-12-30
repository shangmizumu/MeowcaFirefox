# MeowcaFirefox

让 Firefox 原生界面“透出 Windows 11 Mica 磨砂背景”的纯 CSS userChrome 主题。不替换、不重排原生 UI：只把标签栏、地址栏、搜索框、书签栏与扩展工具栏透明化，网页内容区保持不透明。

> Meow · Mica，读作“喵卡”。纯 CSS，无脚本、无网络请求、无遥测、不收集任何数据。仅在 GitHub 发布，不上架 AMO（AMO 不接收 userChrome 主题）。当前版本 **0.2.1**。

## 效果范围

| 表面 | 行为 |
| --- | --- |
| 标签栏 | 垂直标签侧栏与横向标签栏透出 Mica；选中/悬停标签仅叠加半透明罩层与细描边 |
| 地址栏（URL） | 静止透明；聚焦未展开时淡染；展开的下拉结果保持原生实色，保证可读 |
| 搜索框 | 同时适配新版 `#searchbar-new` 与旧版 `#searchbar` |
| 书签栏 | 透明 |
| 扩展工具栏 | 透明，扩展图标直接落在 Mica 上 |
| 网页内容区 | **不透明**，不受影响 |
| 下拉面板 / 菜单 / 弹层 | 保持原生实色 |
| ATBC 协同 | 可选：安装 [Adaptive Tab Bar Color](https://addons.mozilla.org/firefox/addon/adaptive-tab-bar-colour/) 后，按页面主色以可调不透明度叠在 Mica 上；停用 ATBC 自动回到纯 Mica 外观 |

## 系统要求

- **Windows 11**（Mica 仅 Windows 11 提供）
- **Firefox 149.0**（pre-Nova 界面，主题本体已由用户实机验证；其他版本未测试，Nova 新界面不适用）
- `about:config` 中已开启：
  - `widget.windows.mica` = `true`（必需）
  - `widget.windows.mica.toplevel-backdrop` = `1`（推荐，本机验证环境使用）
- Windows 设置 → 个性化 → 颜色 → 透明效果 已开启
- 可选搭配：ATBC 4.2.0、垂直标签（`sidebar.verticalTabs=true`、`sidebar.revamp=true`）、导航栏内搜索框（`#searchbar-new`）、书签栏常显
- 如需加载 userChrome 主题：`toolkit.legacyUserProfileCustomizations.stylesheets` = `true`（安装程序会自动写入 `user.js`）

## 安装

### 方式一：安装程序（推荐）

1. 从 GitHub Releases 下载 `MeowcaFirefox-<version>-installer.exe`（单文件，自带 Tkinter 运行时，无需安装 Python）
2. **完全关闭 Firefox**，双击运行安装程序
3. 选择 Firefox 配置文件，按需调整外观与作用域，点击“安装 / 更新主题”
4. 重新启动 Firefox

安装程序界面（Tkinter，适配 Windows DPI 缩放）提供：

- **配置文件选择**：自动读取 `profiles.ini`，默认选中 `[Install…] Default` 指向的配置文件；已安装过本主题的配置会优先选中并回填上次设置。
- **明暗方案**：浅色 Mica / 深色 Mica（同步切换文字、弹层与标签配色）。
- **模糊度**：0–40 px，对应 `--pm-backdrop-filter`（`0` = 仅使用系统 Mica 原样，即 `none`）。
- **底色**：任意颜色 + 0–100% 不透明度，对应 `--pm-tint-color` / `--pm-tint-alpha`（默认 `#ffffff` / `0%`，即不额外叠色）。
- **作用域**：标签栏（含垂直标签侧栏）、地址栏与搜索框、导航栏与扩展工具栏、书签栏、侧栏面板。取消勾选的作用域由 `pure-mica-options.css` 覆盖回不透明中性底色。

安装程序会：

- 将 `pure-mica.css`、`pure-mica-config.css`、`pure-mica-options.css` 写入 `<profile>/chrome/`，并写入记录本次选项的 `pure-mica-settings.json`；
- 生成 `<profile>/chrome/userChrome.css` 入口（依次导入配置、主题、作用域覆盖）；
- 若已有 `userChrome.css`，且不是本安装程序生成的入口，会先备份为 `userChrome.css.meowca-backup`（已有备份不覆盖）；
- 清理 0.1.0 版本遗留的 `chrome/meowca/` 子目录；
- 在 `<profile>/user.js` 中补充 `toolkit.legacyUserProfileCustomizations.stylesheets = true`（已有该首选项时不重复写入）。

安装程序不联网、不写注册表、不常驻后台。因未做代码签名，首次运行可能出现 SmartScreen 提示，选择“更多信息 → 仍要运行”即可。

### 方式二：手动安装

1. 将本仓库 `chrome/` 下的 `pure-mica.css`、`pure-mica-config.css`、`pure-mica-options.css` 复制到 `<profile>/chrome/`；
2. 将 `chrome/userChrome.css` 复制到 `<profile>/chrome/userChrome.css`（若已有同名文件请先备份）；
3. 在 `about:config` 中把 `toolkit.legacyUserProfileCustomizations.stylesheets` 设为 `true`；
4. 重启 Firefox。

`<profile>` 可通过 `about:support` 的“配置文件夹”找到，通常位于 `%APPDATA%\Mozilla\Firefox\Profiles\<随机前缀>.<配置名>\`。

## 卸载 / 回滚

- **安装程序**：打开安装程序，选择对应配置文件，点击“卸载并恢复”。将：
  1. 删除 `chrome/` 下的 `pure-mica*.css`、`pure-mica-options.css`、`pure-mica-settings.json` 与残留的 `chrome/meowca/` 旧目录；
  2. 若 `userChrome.css` 是本安装程序生成的入口，则删除它，并按优先级寻找**真正的旧版备份**自动恢复：
     - `userChrome.css.meowca-backup` → `userChrome.foxmica.css.bak` → `userChrome.css.bak` → `userChrome.css.backup` → `userChrome.bak`
     - 备份内容若本身还是 Meowca 旧入口（含 `MeowcaFirefox` 或导入 `pure-mica.css`），会自动跳过继续找更早的备份；
     - 若最终恢复的是旧版 FoxMica 备份 `userChrome.foxmica.css.bak`（上一个 agent 使用的非标准命名），并且当前没有 `userContent.css`，还会把 `userContent.disabled.foxmica.bak`（或 `userContent.foxmica.css.bak`）恢复为 `userContent.css`；
     - 若找不到任何可用备份，则只移除入口并如实提示“当前没有 userChrome.css”。
  3. 从 `user.js` 中移除安装程序写入的带标记首选项行；若 `user.js` 因此变空，则删除该文件恢复原状。
- **手动**：删除上述三个 CSS 与 `userChrome.css`，恢复你自己的备份；在 `about:config` 中按需关闭 `toolkit.legacyUserProfileCustomizations.stylesheets`；重启 Firefox。

## 调参

所有可调项集中在 `chrome/pure-mica-config.css`（安装后位于 `<profile>/chrome/pure-mica-config.css`），修改保存并重启 Firefox 生效；也可以直接用安装程序界面调整后重新“安装 / 更新主题”。

| 变量 | 默认值 | 含义 |
| --- | --- | --- |
| `--pm-color-scheme` | `light` | 界面明暗方案：`light` 或 `dark`（跟随 Windows“应用模式”） |
| `--pm-ink` | `#15141a` | 无动态主题时的主文字 / 图标色 |
| `--pm-ink-muted` | `#52525e` | 次要文字（未选中标签等） |
| `--pm-panel` | `#ffffff` | 弹层 / 下拉 / 普通输入框的中性实色底 |
| `--pm-tab-selected` | `rgb(255 255 255 / 60%)` | 选中标签罩层 |
| `--pm-tab-ring` | `rgb(0 0 0 / 8%)` | 选中标签 1px 内描边 |
| `--pm-tab-hover` | `rgb(255 255 255 / 32%)` | 未选中标签悬停罩层 |
| `--pm-field-focus` | `rgb(255 255 255 / 62%)` | 聚焦未展开的地址栏 / 搜索框淡染 |
| `--pm-tint-color` | `#ffffff` | 底色（tint）颜色；ATBC 生效时由 ATBC 配色接管 |
| `--pm-tint-alpha` | `0%` | 底色不透明度：`0%` = 纯 Mica，建议 0%–60% |
| `--pm-backdrop-filter` | `none` | 额外模糊：`none` 或 `blur(16px)`–`blur(32px)` 等 |
| `--pm-atbc-strip-alpha` | `35%` | ATBC 生效时顶栏 / 侧栏主色不透明度（0% = 纯 Mica） |
| `--pm-atbc-tab-alpha` | `45%` | ATBC 生效时选中标签染色不透明度 |
| `--pm-atbc-field-alpha` | `55%` | ATBC 生效时聚焦输入框淡染不透明度 |

作用域由 `chrome/pure-mica-options.css` 控制（通常由安装程序生成；默认无覆盖规则，表示全部启用）。黑暗配色备选值见配置文件中注释。

## 已验证与未验证

已在 **Windows 11 + Firefox 149.0** 由用户实机验证：

- 纯 Mica 模式（未启用 ATBC / 无动态主题）：顶栏、地址栏、搜索框、书签栏、扩展图标区、垂直标签侧栏全部透出 Mica 模糊；选中标签与文字可读；网页保持不透明
- ATBC 4.2.0 协同：页面主色按比例叠为半透明染色，文字清晰，网页本身不被染色
- 新版搜索框 `#searchbar-new` 与地址栏一致透出 Mica
- 安全审计：主题为纯 CSS，无 `@import` 远程资源、无 `url()`、无 JS、无隐藏安全标识 UI 的规则

0.2.0 新增能力中：安装程序已在本机实测静默安装/卸载、旧版备份识别与恢复、DPI 125% 界面截图检查；**模糊度（`backdrop-filter`）、底色叠加与作用域覆盖在 Firefox 中的实际观感尚未截图验证**，它们保持默认值时与原验证版本完全一致（`--pm-tint-alpha: 0%`、`--pm-backdrop-filter: none`、无作用域覆盖）。

以下场景未逐一截图验证，可能需要在你的环境中微调：横向标签布局、`[open]` 展开态下拉、侧栏面板（书签 / 历史）、标签组、多选堆叠标签、全屏 F11、最大化 / 还原切换、深色 Mica、Firefox 其他版本。

## 隐私

MeowcaFirefox 及其安装程序不收集、不存储、不传输任何数据，不发起网络请求。详见 [隐私政策](https://shangmizumu.github.io/privacy/meowcafirefox/)。

## 开发与构建

```powershell
# 需要 Python 3.11+（自带 tkinter）与 PyInstaller；图标生成需要 Pillow
py -m pip install pyinstaller pillow
py installer\make_icon.py      # 重新生成 installer\icon.ico（可选）
powershell -ExecutionPolicy Bypass -File installer\build.ps1 -Version 0.2.1
```

`build.ps1` 用 PyInstaller 生成单文件窗口程序 `dist/MeowcaFirefox-0.2.1-installer.exe`（约 11.5 MB，内含 Tkinter 运行时与 4 个 CSS 资源）；中间产物在 `build/`（已忽略）。

静默模式（脚本 / 测试用，源文件与 exe 均支持）：

```powershell
.\dist\MeowcaFirefox-0.2.1-installer.exe --silent --profile "<profile 目录>" --install `
    --blur 24 --tint-color "#112233" --tint-alpha 30 --scheme dark --scopes tabs,urlbar,toolbars,bookmarks,sidebar
.\dist\MeowcaFirefox-0.2.1-installer.exe --silent --profile "<profile 目录>" --uninstall
```

退出码：`0` 成功，`1` 运行失败，`2` 参数错误。

## 目录结构

```text
MeowcaFirefox/
├─ chrome/
│  ├─ userChrome.css          入口（@import 配置、主题本体、作用域覆盖）
│  ├─ pure-mica-config.css    用户配置（可调变量）
│  ├─ pure-mica.css           主题本体
│  └─ pure-mica-options.css   作用域覆盖（安装程序按勾选生成）
├─ installer/
│  ├─ meowca_installer.py     Tkinter 安装/卸载程序（DPI 适配 + 静默 CLI）
│  ├─ build.ps1               PyInstaller 构建脚本
│  ├─ make_icon.py            生成 icon.ico
│  └─ icon.ico                安装程序图标
├─ LICENSE                    MIT
└─ README.md
```

## 声明

本项目为独立作品，与 Mozilla、FoxMica、FoxOne 均无关联；“Firefox”为 Mozilla Foundation 的商标。早期曾参考并保留了本机原有的 FoxMica 资产用于回滚，本仓库不包含这些文件，仅包含验证通过的 `pure-mica.css` 派生主题。
