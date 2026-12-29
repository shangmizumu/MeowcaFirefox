# MeowcaFirefox

让 Firefox 原生界面“透出 Windows 11 Mica 磨砂背景”的纯 CSS userChrome 主题。不替换、不重排原生 UI：只把标签栏、地址栏、搜索框、书签栏与扩展工具栏透明化，网页内容区保持不透明。

> Meow · Mica，读作“喵卡”。纯 CSS，无脚本、无网络请求、无遥测、不收集任何数据。仅在 GitHub 发布，不上架 AMO（AMO 不接收 userChrome 主题）。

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
- **Firefox 149.0**（pre-Nova 界面，已实机验证；其他版本未测试，Nova 新界面不适用）
- `about:config` 中已开启：
  - `widget.windows.mica` = `true`（必需）
  - `widget.windows.mica.toplevel-backdrop` = `1`（推荐，本机验证环境使用）
- Windows 设置 → 个性化 → 颜色 → 透明效果 已开启
- 可选搭配：ATBC 4.2.0、垂直标签（`sidebar.verticalTabs=true`、`sidebar.revamp=true`）、导航栏内搜索框（`#searchbar-new`）、书签栏常显
- 如需加载 userChrome 主题：`toolkit.legacyUserProfileCustomizations.stylesheets` = `true`（安装程序会自动写入 `user.js`）

## 安装

### 方式一：安装程序（推荐）

1. 从 [GitHub Releases](../../releases/latest) 下载 `MeowcaFirefox-<version>-installer.exe`
2. **完全关闭 Firefox**，双击运行安装程序
3. 选择要安装的 Firefox 配置文件（默认已选中默认配置），点击“安装主题”
4. 重新启动 Firefox

安装程序会：

- 将主题文件复制到 `<profile>/chrome/meowca/`，并生成 `<profile>/chrome/userChrome.css` 入口；
- 若已有 `userChrome.css`，先备份为 `userChrome.css.meowca-backup`；
- 在 `<profile>/user.js` 中补充 `toolkit.legacyUserProfileCustomizations.stylesheets = true`（已有该首选项时不重复写入）。

安装程序不联网、不写注册表、不常驻后台。因未做代码签名，首次运行可能出现 SmartScreen 提示，选择“更多信息 → 仍要运行”即可。

### 方式二：手动安装

1. 将 `chrome/meowca/` 整个目录复制到 `<profile>/chrome/meowca/`；
2. 复制本仓库的 `chrome/userChrome.css` 到 `<profile>/chrome/userChrome.css`（若已有同名文件请先备份）；
3. 在 `about:config` 中把 `toolkit.legacyUserProfileCustomizations.stylesheets` 设为 `true`；
4. 重启 Firefox。

`<profile>` 可通过 `about:support` 的“配置文件夹”找到，通常位于 `%APPDATA%\Mozilla\Firefox\Profiles\<随机前缀>.<配置名>\`。

## 卸载 / 回滚

- **安装程序**：打开安装程序，选择对应配置文件，点击“卸载主题”。将移除 `chrome/meowca/` 与入口 `userChrome.css`（若存在备份则自动恢复），并移除安装程序写入 `user.js` 的首选项行；重启 Firefox。
- **手动**：删除 `<profile>/chrome/meowca/` 与 `<profile>/chrome/userChrome.css`，恢复你自己的 `userChrome.css` 备份；在 `about:config` 中按需关闭 `toolkit.legacyUserProfileCustomizations.stylesheets`；重启 Firefox。

## 调参

所有可调项集中在 `chrome/meowca/pure-mica-config.css`（安装后位于 `<profile>/chrome/meowca/pure-mica-config.css`），修改保存并重启 Firefox 生效：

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
| `--pm-atbc-strip-alpha` | `35%` | ATBC 生效时顶栏 / 侧栏主色不透明度（0% = 纯 Mica） |
| `--pm-atbc-tab-alpha` | `45%` | ATBC 生效时选中标签染色不透明度 |
| `--pm-atbc-field-alpha` | `55%` | ATBC 生效时聚焦输入框淡染不透明度 |

**深色 Mica**：Windows 应用模式为深色时，把 `--pm-color-scheme` 改为 `dark`，并用配置文件中注释里的“深色 Mica 备选”值替换对应浅色值。

## 已验证与未验证

已在 **Windows 11 + Firefox 149.0** 实机验证通过：

- 纯 Mica 模式（未启用 ATBC / 无动态主题）：顶栏、地址栏、搜索框、书签栏、扩展图标区、垂直标签侧栏全部透出 Mica 模糊；选中标签与文字可读；网页保持不透明
- ATBC 4.2.0 协同：页面主色（蓝 / 绿测试页）按比例叠为半透明染色，文字清晰，网页本身不被染色
- 新版搜索框 `#searchbar-new` 与地址栏一致透出 Mica
- 安全审计：主题为纯 CSS，无 `@import` 远程资源、无 `url()`、无 JS、无隐藏安全标识 UI 的规则

以下场景**尚未逐一截图验证**，可能需要在你的环境中微调：横向标签布局、`[open]` 展开态下拉、侧栏面板（书签 / 历史）、标签组、多选堆叠标签、全屏 F11、最大化 / 还原切换、深色 Mica、Firefox 其他版本。

## 隐私

MeowcaFirefox 及其安装程序不收集、不存储、不传输任何数据，不发起网络请求。详见 [隐私政策](https://shangmizumu.github.io/privacy/meowcafirefox/)。

## 开发与构建

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1 -Version 0.1.0
```

使用 Windows 自带的 .NET Framework 4.8 `csc.exe` 编译，无需安装 SDK 或任何依赖；产物位于 `dist/MeowcaFirefox-0.1.0-installer.exe`（约几十 KB）。安装程序内嵌 `chrome/` 下的三个 CSS 文件作为资源，因此修改主题只需改 `chrome/` 后重新构建。

静默模式（脚本 / 测试用）：

```powershell
.\dist\MeowcaFirefox-0.1.0-installer.exe --silent --profile "<profile 目录>" --install
.\dist\MeowcaFirefox-0.1.0-installer.exe --silent --profile "<profile 目录>" --uninstall
```

## 目录结构

```text
MeowcaFirefox/
├─ chrome/
│  ├─ userChrome.css          入口（@import 配置与主题本体）
│  ├─ pure-mica-config.css    用户配置（唯一需要修改的文件）
│  └─ pure-mica.css           主题本体
├─ installer/
│  ├─ MeowcaInstaller.cs      WinForms 安装/卸载程序源码
│  └─ build.ps1               构建脚本（系统 csc.exe）
├─ LICENSE                    MIT
└─ README.md
```

## 声明

本项目为独立作品，与 Mozilla、FoxMica、FoxOne 均无关联；“Firefox”为 Mozilla Foundation 的商标。早期曾参考并保留了本机原有的 FoxMica 资产用于回滚，本仓库不包含这些文件，仅包含验证通过的 `pure-mica.css` 派生主题。
