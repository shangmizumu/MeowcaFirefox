// MeowcaFirefox lightweight installer / uninstaller.
// Target: .NET Framework 4.8 (in-box on Windows 11), compiled with the system csc.exe.
// No network access, no registry writes, no background process, no telemetry.
//
// Silent mode (for scripts / testing):
//   MeowcaFirefox-<version>-installer.exe --silent --profile "<profile dir>" --install
//   MeowcaFirefox-<version>-installer.exe --silent --profile "<profile dir>" --uninstall

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

namespace MeowcaFirefox
{
    internal sealed class ProfileInfo
    {
        public string Name;
        public string Path;
        public bool IsDefault;
        public override string ToString()
        {
            return Name + "  —  " + Path;
        }
    }

    internal static class Core
    {
        public const string ResourceEntry = "MeowcaFirefox.chrome.userChrome.css";
        public const string ResourceConfig = "MeowcaFirefox.chrome.pure-mica-config.css";
        public const string ResourceTheme = "MeowcaFirefox.chrome.pure-mica.css";

        public const string OwnMarker = "MeowcaFirefox 入口";
        public const string PrefKey = "toolkit.legacyUserProfileCustomizations.stylesheets";
        public const string UserJsMarker = "// MeowcaFirefox: enable userChrome.css (added by installer)";

        public static string ReadResource(string name)
        {
            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream stream = asm.GetManifestResourceStream(name))
            {
                if (stream == null) throw new InvalidOperationException("Missing embedded resource: " + name);
                using (StreamReader reader = new StreamReader(stream, Encoding.UTF8))
                {
                    return reader.ReadToEnd();
                }
            }
        }

        public static List<ProfileInfo> LoadProfiles()
        {
            List<ProfileInfo> result = new List<ProfileInfo>();
            string appData = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
            string iniPath = Path.Combine(Path.Combine(Path.Combine(appData, "Mozilla"), "Firefox"), "profiles.ini");
            if (!File.Exists(iniPath)) return result;

            string profilesRoot = Path.GetDirectoryName(iniPath);
            List<Dictionary<string, string>> sections = new List<Dictionary<string, string>>();
            List<string> sectionNames = new List<string>();
            Dictionary<string, string> current = null;

            string[] lines = File.ReadAllLines(iniPath);
            for (int i = 0; i < lines.Length; i++)
            {
                string line = lines[i].Trim();
                if (line.Length == 0 || line.StartsWith("#") || line.StartsWith(";")) continue;
                if (line.StartsWith("[") && line.EndsWith("]"))
                {
                    current = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
                    sections.Add(current);
                    sectionNames.Add(line.Substring(1, line.Length - 2));
                    continue;
                }
                int eq = line.IndexOf('=');
                if (current != null && eq > 0)
                {
                    current[line.Substring(0, eq).Trim()] = line.Substring(eq + 1).Trim();
                }
            }

            // Default profile path recorded by [Install...] sections (or legacy Default=1).
            string defaultPath = null;
            for (int i = 0; i < sections.Count; i++)
            {
                string section = sectionNames[i];
                string def;
                if (section.StartsWith("Install", StringComparison.OrdinalIgnoreCase) && sections[i].TryGetValue("Default", out def) && def.Length > 0)
                {
                    defaultPath = ResolveProfilePath(profilesRoot, def, true);
                }
                else if (section.StartsWith("Profile", StringComparison.OrdinalIgnoreCase) && sections[i].TryGetValue("Default", out def) && def == "1")
                {
                    string rel;
                    if (sections[i].TryGetValue("Path", out rel)) defaultPath = ResolveProfilePath(profilesRoot, rel, IsRelative(sections[i]));
                }
            }

            for (int i = 0; i < sections.Count; i++)
            {
                if (!sectionNames[i].StartsWith("Profile", StringComparison.OrdinalIgnoreCase)) continue;
                string path;
                if (!sections[i].TryGetValue("Path", out path) || path.Length == 0) continue;
                string name;
                if (!sections[i].TryGetValue("Name", out name) || name.Length == 0) name = path;
                ProfileInfo info = new ProfileInfo();
                info.Name = name;
                info.Path = ResolveProfilePath(profilesRoot, path, IsRelative(sections[i]));
                info.IsDefault = defaultPath != null && string.Equals(Path.GetFullPath(info.Path), Path.GetFullPath(defaultPath), StringComparison.OrdinalIgnoreCase);
                result.Add(info);
            }
            return result;
        }

        private static bool IsRelative(Dictionary<string, string> section)
        {
            string value;
            if (section.TryGetValue("IsRelative", out value)) return value == "1";
            return true;
        }

        private static string ResolveProfilePath(string profilesRoot, string path, bool isRelative)
        {
            string normalized = path.Replace('/', '\\');
            if (!isRelative && Path.IsPathRooted(normalized)) return normalized;
            return Path.GetFullPath(Path.Combine(profilesRoot, normalized));
        }

        public static string Install(string profileDir)
        {
            if (string.IsNullOrEmpty(profileDir) || !Directory.Exists(profileDir))
                throw new DirectoryNotFoundException("未找到 Firefox 配置文件目录：" + profileDir);

            string chromeDir = Path.Combine(profileDir, "chrome");
            string themeDir = Path.Combine(chromeDir, "meowca");
            Directory.CreateDirectory(themeDir);

            string entryPath = Path.Combine(chromeDir, "userChrome.css");
            string backupPath = Path.Combine(chromeDir, "userChrome.css.meowca-backup");

            bool backupCreated = false;
            if (File.Exists(entryPath))
            {
                string existing = File.ReadAllText(entryPath, Encoding.UTF8);
                if (existing.IndexOf(OwnMarker, StringComparison.Ordinal) < 0 && !File.Exists(backupPath))
                {
                    File.Copy(entryPath, backupPath, false);
                    backupCreated = true;
                }
            }

            File.WriteAllText(Path.Combine(themeDir, "pure-mica-config.css"), ReadResource(ResourceConfig), new UTF8Encoding(false));
            File.WriteAllText(Path.Combine(themeDir, "pure-mica.css"), ReadResource(ResourceTheme), new UTF8Encoding(false));
            File.WriteAllText(entryPath, ReadResource(ResourceEntry), new UTF8Encoding(false));

            bool prefAdded = EnsureUserJsPref(profileDir);

            StringBuilder sb = new StringBuilder();
            sb.AppendLine("主题已安装到：");
            sb.AppendLine(profileDir);
            sb.AppendLine();
            sb.AppendLine("请完全关闭并重新启动 Firefox 使主题生效。");
            if (backupCreated) sb.AppendLine("原有的 userChrome.css 已备份为 userChrome.css.meowca-backup。");
            if (!prefAdded) sb.AppendLine("user.js 中已存在 toolbar / userChrome 首选项，未重复写入。");
            return sb.ToString();
        }

        private static bool EnsureUserJsPref(string profileDir)
        {
            string userJs = Path.Combine(profileDir, "user.js");
            string existing = File.Exists(userJs) ? File.ReadAllText(userJs, Encoding.UTF8) : "";
            if (existing.IndexOf(PrefKey, StringComparison.Ordinal) >= 0) return false;

            StringBuilder block = new StringBuilder();
            block.AppendLine(UserJsMarker);
            block.AppendLine("user_pref(\"" + PrefKey + "\", true);");
            string prefix = existing.Length > 0 && !existing.EndsWith("\n") ? existing + "\r\n" : existing;
            File.WriteAllText(userJs, prefix + block.ToString(), new UTF8Encoding(false));
            return true;
        }

        public static string Uninstall(string profileDir)
        {
            if (string.IsNullOrEmpty(profileDir) || !Directory.Exists(profileDir))
                throw new DirectoryNotFoundException("未找到 Firefox 配置文件目录：" + profileDir);

            string chromeDir = Path.Combine(profileDir, "chrome");
            string themeDir = Path.Combine(chromeDir, "meowca");
            string entryPath = Path.Combine(chromeDir, "userChrome.css");
            string backupPath = Path.Combine(chromeDir, "userChrome.css.meowca-backup");

            bool removed = false;
            if (Directory.Exists(themeDir))
            {
                Directory.Delete(themeDir, true);
                removed = true;
            }

            if (File.Exists(entryPath))
            {
                string existing = File.ReadAllText(entryPath, Encoding.UTF8);
                if (existing.IndexOf(OwnMarker, StringComparison.Ordinal) >= 0)
                {
                    File.Delete(entryPath);
                    if (File.Exists(backupPath))
                    {
                        File.Move(backupPath, entryPath);
                        removed = true;
                    }
                }
            }

            bool prefRemoved = RemoveUserJsPref(profileDir);

            StringBuilder sb = new StringBuilder();
            if (removed)
            {
                sb.AppendLine("主题已卸载。");
                if (File.Exists(entryPath)) sb.AppendLine("已恢复原有的 userChrome.css 备份。");
                sb.AppendLine("请重启 Firefox；若界面未恢复，请在 about:config 中确认首选项已关闭。");
            }
            else
            {
                sb.AppendLine("未在该配置文件中检测到 MeowcaFirefox 安装。");
            }
            if (prefRemoved) sb.AppendLine("已从 user.js 移除安装程序写入的首选项行。");
            return sb.ToString();
        }

        private static bool RemoveUserJsPref(string profileDir)
        {
            string userJs = Path.Combine(profileDir, "user.js");
            if (!File.Exists(userJs)) return false;
            string[] lines = File.ReadAllLines(userJs, Encoding.UTF8);
            List<string> kept = new List<string>();
            bool removed = false;
            bool skipNext = false;
            for (int i = 0; i < lines.Length; i++)
            {
                string trimmed = lines[i].Trim();
                if (trimmed.StartsWith("// MeowcaFirefox:", StringComparison.Ordinal))
                {
                    skipNext = true;
                    removed = true;
                    continue;
                }
                if (skipNext && trimmed.IndexOf(PrefKey, StringComparison.Ordinal) >= 0)
                {
                    skipNext = false;
                    continue;
                }
                skipNext = false;
                kept.Add(lines[i]);
            }
            if (!removed) return false;
            File.WriteAllLines(userJs, kept.ToArray(), new UTF8Encoding(false));
            return true;
        }

        public static bool IsFirefoxRunning()
        {
            return Process.GetProcessesByName("firefox").Length > 0;
        }
    }

    internal sealed class MainForm : Form
    {
        private readonly ComboBox profileBox = new ComboBox();
        private readonly Label statusLabel = new Label();
        private readonly Button installButton = new Button();
        private readonly Button uninstallButton = new Button();
        private List<ProfileInfo> profiles = new List<ProfileInfo>();

        public MainForm()
        {
            Text = "MeowcaFirefox 安装程序";
            StartPosition = FormStartPosition.CenterScreen;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            ClientSize = new Size(580, 360);
            Font = new Font("Microsoft YaHei UI", 9F);
            BackColor = Color.White;

            Label title = new Label();
            title.Text = "MeowcaFirefox";
            title.Font = new Font("Microsoft YaHei UI", 16F, FontStyle.Bold);
            title.AutoSize = true;
            title.Location = new Point(24, 20);
            Controls.Add(title);

            Label subtitle = new Label();
            subtitle.Text = "让 Firefox 原生界面透出 Windows 11 Mica 磨砂背景的纯 CSS 主题";
            subtitle.AutoSize = true;
            subtitle.ForeColor = Color.FromArgb(82, 82, 94);
            subtitle.Location = new Point(27, 58);
            Controls.Add(subtitle);

            Label profileLabel = new Label();
            profileLabel.Text = "Firefox 配置文件（Profile）：";
            profileLabel.AutoSize = true;
            profileLabel.Location = new Point(27, 106);
            Controls.Add(profileLabel);

            profileBox.DropDownStyle = ComboBoxStyle.DropDownList;
            profileBox.Location = new Point(27, 130);
            profileBox.Size = new Size(526, 26);
            Controls.Add(profileBox);

            Label note = new Label();
            note.Text = "要求：Windows 11 · Firefox 149（其他版本未验证）· about:config 中已开启 widget.windows.mica = true\r\n" +
                        "安装前请完全关闭 Firefox。安装仅复制 CSS 文件并写入 user.js 首选项，不联网、不写注册表。";
            note.AutoSize = true;
            note.ForeColor = Color.FromArgb(82, 82, 94);
            note.Location = new Point(27, 172);
            Controls.Add(note);

            installButton.Text = "安装主题";
            installButton.Size = new Size(150, 36);
            installButton.Location = new Point(27, 252);
            installButton.Click += OnInstallClick;
            Controls.Add(installButton);

            uninstallButton.Text = "卸载主题";
            uninstallButton.Size = new Size(150, 36);
            uninstallButton.Location = new Point(191, 252);
            uninstallButton.Click += OnUninstallClick;
            Controls.Add(uninstallButton);

            statusLabel.AutoSize = false;
            statusLabel.Size = new Size(526, 44);
            statusLabel.Location = new Point(27, 300);
            statusLabel.ForeColor = Color.FromArgb(82, 82, 94);
            Controls.Add(statusLabel);

            Load += OnLoad;
        }

        private void OnLoad(object sender, EventArgs e)
        {
            profiles = Core.LoadProfiles();
            profileBox.Items.Clear();
            int selected = 0;
            for (int i = 0; i < profiles.Count; i++)
            {
                profileBox.Items.Add(profiles[i].ToString());
                if (profiles[i].IsDefault) selected = i;
            }
            if (profiles.Count == 0)
            {
                profileBox.Enabled = false;
                installButton.Enabled = false;
                uninstallButton.Enabled = false;
                statusLabel.Text = "未找到 Firefox 配置文件（" + Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Mozilla\\Firefox\\profiles.ini") + "）。请先运行一次 Firefox。";
            }
            else
            {
                profileBox.SelectedIndex = selected;
                statusLabel.Text = "已检测到 " + profiles.Count + " 个配置文件。";
            }
        }

        private string SelectedProfile()
        {
            if (profileBox.SelectedIndex < 0 || profileBox.SelectedIndex >= profiles.Count) return null;
            return profiles[profileBox.SelectedIndex].Path;
        }

        private void OnInstallClick(object sender, EventArgs e)
        {
            string profile = SelectedProfile();
            if (profile == null) return;
            if (Core.IsFirefoxRunning())
            {
                MessageBox.Show(this, "请先完全关闭 Firefox，然后再点击“安装主题”。", "MeowcaFirefox", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            DialogResult confirm = MessageBox.Show(this, "将把主题安装到：\r\n" + profile + "\r\n\r\n已存在的 userChrome.css 会自动备份。继续吗？", "MeowcaFirefox", MessageBoxButtons.OKCancel, MessageBoxIcon.Question);
            if (confirm != DialogResult.OK) return;
            try
            {
                string result = Core.Install(profile);
                statusLabel.Text = "安装完成。";
                MessageBox.Show(this, result, "MeowcaFirefox", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
            catch (Exception ex)
            {
                statusLabel.Text = "安装失败。";
                MessageBox.Show(this, "安装失败：\r\n" + ex.Message, "MeowcaFirefox", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private void OnUninstallClick(object sender, EventArgs e)
        {
            string profile = SelectedProfile();
            if (profile == null) return;
            if (Core.IsFirefoxRunning())
            {
                MessageBox.Show(this, "请先完全关闭 Firefox，然后再点击“卸载主题”。", "MeowcaFirefox", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            DialogResult confirm = MessageBox.Show(this, "将从以下配置文件卸载 MeowcaFirefox：\r\n" + profile + "\r\n\r\n若有备份的 userChrome.css 会自动恢复。继续吗？", "MeowcaFirefox", MessageBoxButtons.OKCancel, MessageBoxIcon.Question);
            if (confirm != DialogResult.OK) return;
            try
            {
                string result = Core.Uninstall(profile);
                statusLabel.Text = "卸载完成。";
                MessageBox.Show(this, result, "MeowcaFirefox", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
            catch (Exception ex)
            {
                statusLabel.Text = "卸载失败。";
                MessageBox.Show(this, "卸载失败：\r\n" + ex.Message, "MeowcaFirefox", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }
    }

    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            bool silent = false;
            bool install = false;
            bool uninstall = false;
            string profile = null;

            for (int i = 0; i < args.Length; i++)
            {
                string arg = args[i];
                if (arg == "--silent") silent = true;
                else if (arg == "--install") install = true;
                else if (arg == "--uninstall") uninstall = true;
                else if (arg == "--profile" && i + 1 < args.Length) { profile = args[++i]; }
                else if (arg.StartsWith("--profile=", StringComparison.Ordinal)) profile = arg.Substring("--profile=".Length);
            }

            if (silent)
            {
                try
                {
                    if (install == uninstall || profile == null) return 2;
                    if (install) Core.Install(profile);
                    else Core.Uninstall(profile);
                    return 0;
                }
                catch
                {
                    return 1;
                }
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
            return 0;
        }
    }
}
