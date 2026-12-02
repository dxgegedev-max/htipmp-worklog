# htipmp-worklog

> 海泰项目管理一体化平台（htipmp）每日工作日志自动化 · Agent Skill / Python CLI

[![version](https://img.shields.io/badge/version-1.0.1-blue.svg)](CHANGELOG.md)
[![python](https://img.shields.io/badge/python-3.9%2B-3776AB.svg)](https://www.python.org/)
[![license](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

每天在 `ht.haitaiinc.com` 上选任务、写日志、提交，重复且容易忘。这个技能把整套流程交给 AI Agent 或一条命令完成：

- 自动登录（Cookie 会话，登录一次即可复用配置）
- 自动列出「我的工程任务 / 我的任务」，按任务 ID 选择
- 用户没给内容时，读取该任务历史日志生成当天草稿
- 保存前校验：未来日期、报销锁定、敏感词、当日 24 小时上限、合同/人员匹配
- 保存后回查确认，支持查看和删除当天日志
- Windows PowerShell 下提供 `--out`，避免中文 JSON 被截断

---

## 目录

- [环境要求](#环境要求)
- [一键安装](#一键安装)
  - [给 AI Agent 的安装提示词](#给-ai-agent-的安装提示词)
  - [命令行一键安装](#命令行一键安装)
  - [手动安装](#手动安装)
- [首次配置](#首次配置)
- [使用](#使用)
- [命令速查](#命令速查)
- [工作原理](#工作原理)
- [安全与隐私](#安全与隐私)
- [项目结构](#项目结构)
- [常见问题](#常见问题)
- [更新与卸载](#更新与卸载)
- [免责声明](#免责声明)
- [License](#license)

---

## 环境要求

| 项目 | 要求 |
|---|---|
| Python | 3.9+ |
| 依赖 | [`requests`](https://pypi.org/project/requests/) |
| 系统 | Windows 10/11、macOS、Linux 均可 |
| 账号 | 海泰项目管理平台（htipmp）授权账号 |
| 客户端 | 任意支持 Skills 的 Agent（OpenCode、Claude Code、Codex 等），或纯 CLI（可选） |

---

## 一键安装

> 下面的安装命令已指向本仓库。如果 Fork 了本项目，把 `dxgegedev-max` 换成你自己的 GitHub 用户名即可。

### 给 AI Agent 的安装提示词

把整段复制给任意 AI Agent（OpenCode、Claude Code、Codex、Cursor、Windsurf 等）。它会按自身规范安装；不支持技能机制的 Agent 也能用，脚本可以直接当普通 CLI 调用：

```text
帮我安装 htipmp-worklog 技能（海泰项目管理平台工作日志自动化，Python CLI + Skill）。

仓库：https://github.com/dxgegedev-max/htipmp-worklog

1. 把仓库克隆或下载到你的技能目录（skills 目录），目录名用 htipmp-worklog：
   - 支持 Agent Skills 的客户端：放到你默认加载技能的目录
   - 不支持技能机制：放到任意固定目录（如 ~/.local/share/htipmp-worklog），之后直接用 CLI 调用
   - 不确定我的客户端该怎么放时，先告诉我计划安装的路径，再继续
2. 保留 SKILL.md、scripts/、references/ 三部分
3. 安装 Python 依赖：python -m pip install requests
4. 运行 <安装目录>/scripts/htipmp.py --version 验证，应输出 htipmp-worklog 1.0.1
5. 告诉我实际安装路径和验证结果，并提醒我配置账号：
   python <安装目录>/scripts/htipmp.py setup --username <用户名>

注意：不要把密码写进任何文件或回复里；没有仓库地址时先问我。
```

### 命令行一键安装

**Windows（PowerShell）**

```powershell
iex ((irm https://raw.githubusercontent.com/dxgegedev-max/htipmp-worklog/main/install.ps1).Content.TrimStart([char]0xFEFF))
```

**macOS / Linux / WSL**

```bash
curl -fsSL https://raw.githubusercontent.com/dxgegedev-max/htipmp-worklog/main/install.sh | bash
```

> Windows 命令里的 `.TrimStart([char]0xFEFF)` 用来去掉脚本开头的 BOM：PowerShell 5.1 直接 `irm | iex` 会把 BOM 当成字符，导致解析失败。也可以先下载再运行：
> `irm <install.ps1 地址> -OutFile "$env:TEMP\htipmp-install.ps1"; & "$env:TEMP\htipmp-install.ps1"`

**已经下载了仓库**（离线安装）：

```powershell
# Windows
.\install.ps1
.\install.ps1 -Dest "D:\my-skills"   # 自定义技能目录
```

```bash
# macOS / Linux
chmod +x install.sh
./install.sh
DEST="$HOME/my-skills" ./install.sh  # 自定义技能目录
```

> 仓库地址不同时：Windows 用 `.\install.ps1 -Repo owner/repo`，macOS/Linux 用 `REPO=owner/repo ./install.sh`；通过 `curl | bash` 安装时可写成 `curl ... | REPO=owner/repo bash`。

安装脚本会：

1. 把 `SKILL.md`、`scripts/`、`references/` 复制到技能目录（默认 `~/.config/opencode/skills/htipmp-worklog`，可用 `-Dest` / `DEST` 指向任意客户端的目录）
2. 检查 Python，缺少 `requests` 时自动 `pip install`
3. 执行 `htipmp.py --version` 验证

### 手动安装

```bash
git clone --depth 1 https://github.com/dxgegedev-max/htipmp-worklog.git
```

把 `SKILL.md`、`scripts/`、`references/` 复制到你所使用 Agent 的技能目录。常见位置：

| 客户端 | 技能目录 |
|---|---|
| OpenCode | `~/.config/opencode/skills/` |
| Claude Code | `~/.claude/skills/` |
| 其他支持 Skills 的客户端 | 按客户端文档，通常是 `~/.<客户端>/skills/` |
| 不支持技能机制的 Agent / 纯 CLI | 任意固定目录，如 `~/tools/htipmp-worklog/` |

Windows（把 `$dst` 换成上表对应的目录）：

```powershell
$dst = "$env:USERPROFILE\.config\opencode\skills\htipmp-worklog"
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item .\htipmp-worklog\SKILL.md, .\htipmp-worklog\scripts, .\htipmp-worklog\references -Destination $dst -Recurse -Force
python -m pip install requests
python "$dst\scripts\htipmp.py" --version
```

macOS / Linux：

```bash
dst="$HOME/.config/opencode/skills/htipmp-worklog"
mkdir -p "$dst"
cp -R htipmp-worklog/SKILL.md htipmp-worklog/scripts htipmp-worklog/references "$dst"/
python3 -m pip install --user requests
python3 "$dst/scripts/htipmp.py" --version
```

> 也可以直接下载 GitHub 的 zip 包，解压后复制 `SKILL.md`、`scripts/`、`references/`。
> 路径只是换个位置，命令完全相同；如果客户端没有技能机制，把 `scripts/htipmp.py` 当普通命令行工具用即可。

---

## 首次配置

先把 `$S` 换成你的实际安装路径（下面以 OpenCode 默认目录为例，其他客户端同理）：

```powershell
$S = "$env:USERPROFILE\.config\opencode\skills\htipmp-worklog\scripts\htipmp.py"
```

保存账号密码（只需一次）：

```powershell
python $S setup --username <用户名> --password <密码> --hours 8
```

也可以只传用户名，让脚本交互式输入密码（不回显）：

```powershell
python $S setup --username <用户名>
```

检查登录和今日状态：

```powershell
python $S doctor
```

输出示例：

```text
配置: C:\Users\me\.config\opencode\htipmp.json (已存在)
密码: 已配置
登录: zhangsan (张三)
任务: 工程 2 个，研发进行中 0 个
今日: 2026-12-01 已写 0 条，合计 0 小时
```

配置默认保存在 `~/.config/opencode/htipmp.json`（Windows 为 `%USERPROFILE%\.config\opencode\htipmp.json`），**包含明文密码**，请勿提交到 Git。也可以用环境变量代替：

```powershell
$env:HTIPMP_USER = "<用户名>"
$env:HTIPMP_PASSWORD = "<密码>"
$env:HTIPMP_BASE = "http://ht.haitaiinc.com:1008/htipmp/"
```

---

## 使用

安装并配置好后，直接对 Agent 说：

```text
写今天的日志
```

Agent 会按 `SKILL.md` 的流程执行：

1. `list` 列出任务，按用户指定的任务 ID 或默认第一个「执行中」任务
2. 用户没给内容时，用 `history` 读取该任务历史日志，生成 2~4 行草稿
3. 汇总任务、项目、日期、工时、类型、内容，向用户确认
4. `save` 保存，再用 `today` 回查，返回日志 ID

手动使用：

```powershell
python $S list
python $S save --task 206638 --content "工作内容" --hours 8
python $S today
```

多行内容：

```powershell
$content = @"
第一件事
第二件事
第三件事
"@
python $S save --task 206638 --content $content --hours 8
```

先预览不保存：

```powershell
python $S save --task 206638 --content "..." --hours 8 --dry-run
```

---

## 命令速查

| 命令 | 说明 |
|---|---|
| `setup` | 保存账号密码到本地配置 |
| `doctor` | 检查配置、登录、任务数量、今日已写日志 |
| `list` | 列出工程 + 研发进行中任务 |
| `list --source eng` | 只看工程任务 |
| `list --source rnd --all` | 研发任务，包含已完成/作废 |
| `history --task <ID> --days 14` | 读取历史日志（生成草稿用） |
| `today` | 查看今天已写日志 |
| `logtypes --task <ID>` | 查看任务可用的日志类型 |
| `save --task <ID> --content "..." --hours 8` | 保存日志 |
| `save ... --dry-run` | 只校验并预览，不保存 |
| `delete --id <日志ID> --task <任务ID>` | 删除错误日志 |

通用选项：

| 选项 | 说明 |
|---|---|
| `--json` | 输出 JSON，可写在子命令前或后 |
| `--out <文件>` | 同时写入 UTF-8 文件（PowerShell 解析 JSON 时推荐） |
| `--username` / `--password` / `--base` | 临时覆盖配置 |
| `--version` | 显示版本 |

在 Windows PowerShell 中解析 JSON 的正确姿势：

```powershell
python $S list --json --out "$env:TEMP\htipmp-list.json"
$data = Get-Content "$env:TEMP\htipmp-list.json" -Raw -Encoding UTF8 | ConvertFrom-Json
```

---

## 工作原理

```
登录 verifyUser
   ↓  Cookie: tokenId / userid_* / name_*
任务列表
   ├─ 工程任务  ipmp.expjmg / Exworklog / taskDate
   └─ 研发任务  ipmp.my / Issuetask / issuetask
   ↓
标签 getLabels（项目名、任务名、类型）
   ↓
校验 checklogdate / checkSensitiveWord / checkPJsave / 当日工时
   ↓
保存 saveLog（data=JSON）
   ↓
回查 logDetails / mylogs 确认
```

所有业务接口统一为：

```
POST do?module=<module>&action=<Action>&method=execute
表单: executeName=<方法名> + 业务参数
```

详细接口说明见 [`references/api.md`](references/api.md)。

---

## 安全与隐私

- 本工具只适用于**你自己的授权账号**，请遵守所在公司的系统使用规定。
- 仓库不包含任何账号、密码或 Cookie；配置只存在本机。
- 登录失败一次即停止，不会反复尝试密码。
- 不写未来日期；当日累计工时超过 24 小时会被拒绝。
- 日志内容会经过站点敏感词校验，命中时按提示换词。
- 删除日志是真实删除，Agent 必须先征得用户确认。
- 历史日志只用于生成草稿，不会伪造用户没做的工作。

---

## 项目结构

```text
htipmp-worklog/
├── SKILL.md              # Agent 技能入口（触发条件 + 流程 + 边界）
├── scripts/
│   └── htipmp.py         # CLI：登录、任务、历史、校验、保存、删除
├── references/
│   └── api.md            # 站点接口参考
├── install.ps1           # Windows 一键安装
├── install.sh            # macOS / Linux 一键安装
├── CHANGELOG.md
├── LICENSE
└── README.md
```

---

## 常见问题

**Q：提示“登录失败”？**
确认用户名密码是否正确，重新执行 `setup`。脚本不会连续重试，避免账号被锁。

**Q：找不到任务？**
`list --source rnd --all` 查看全部研发任务；工程任务来自「我的工程任务」，研发任务来自「我的任务」。

**Q：保存提示“包含敏感词”？**
站点敏感词是硬校验。例如「医院」会被拦截，可写成「院区」「项目」等；按报错里的 `detectedWords` 调整即可。

**Q：保存提示超过 24 小时？**
当天已有日志工时加上本次超过 24 小时，减少本次工时或换日期。

**Q：PowerShell 里 `ConvertFrom-Json` 报错？**
PowerShell 5.1 会用 GBK 解码子进程输出导致中文截断。用 `--out` 写文件后再读：

```powershell
python $S list --json --out "$env:TEMP\htipmp-list.json"
Get-Content "$env:TEMP\htipmp-list.json" -Raw -Encoding UTF8 | ConvertFrom-Json
```

**Q：提示“日期锁定”？**
该日期已完成出差报销，不能再写或改日志。

**Q：删除失败？**
确认日志 ID 与任务 ID 匹配；工程日志和研发日志使用不同删除接口，脚本会自动尝试。

---

## 更新与卸载

更新：重新运行安装脚本即可覆盖技能文件，账号配置不受影响。

```powershell
iex ((irm https://raw.githubusercontent.com/dxgegedev-max/htipmp-worklog/main/install.ps1).Content.TrimStart([char]0xFEFF))
```

卸载：

```powershell
Remove-Item "$env:USERPROFILE\.config\opencode\skills\htipmp-worklog" -Recurse -Force
Remove-Item "$env:USERPROFILE\.config\opencode\htipmp.json" -Force   # 可选：删除账号配置
```

```bash
rm -rf "$HOME/.config/opencode/skills/htipmp-worklog"
rm -f "$HOME/.config/opencode/htipmp.json"   # 可选
```

版本记录见 [`CHANGELOG.md`](CHANGELOG.md)。

---

## 免责声明

本项目为个人利用业余时间编写的效率工具，**与海泰项目管理平台（htipmp）及其开发、运营、关联公司，以及作者所在单位均无任何隶属、授权、合作、背书或雇佣关系**。项目不代表上述任何一方的官方立场，相关问题请勿向其反馈或追责。

- **仅供个人自用**：使用者必须是对应系统的合法授权用户，并自行遵守所在单位的规章制度、保密要求、数据安全与审计规定，以及当地法律法规。
- **风险自负**：因使用、误用或无法使用本工具而产生的任何直接或间接后果——包括但不限于日志内容错误、工时或数据异常、账号被限制、数据泄露、违反公司规定或法律——均由使用者自行承担，**与作者本人无关**，作者不承担任何责任。
- **无担保**：本项目按“现状（AS IS）”提供，不附带任何明示或暗示的担保，包括但不限于适用性、稳定性与无错误。站点接口、页面或校验规则可能随时变更，导致功能失效。
- **数据与凭证**：请勿将账号、密码、Cookie、日志内容或任何公司数据提交到本仓库、Issue、PR 或其他公开渠道；由此造成的泄露由提交者自行负责。
- **合规使用**：如所在单位禁止使用第三方自动化工具访问内部系统，请立即停止使用本工具。

如果你不同意上述任何一条，请勿安装或使用本项目。

---

## License

[MIT](LICENSE)

---

## English

`htipmp-worklog` is a skill/CLI that automates daily work-log submission on the Haitai project management platform (`ht.haitaiinc.com`).

It logs in with your credentials, lists your engineering/R&D tasks, drafts today's log from your history when no content is given, validates date/hours/sensitive words, saves the log, and verifies it afterwards. It works as a skill for any Agent Skills-compatible client (OpenCode, Claude Code, Codex, Cursor, etc.) or as a standalone Python CLI.

Install:

```bash
curl -fsSL https://raw.githubusercontent.com/dxgegedev-max/htipmp-worklog/main/install.sh | bash
```

Then:

```bash
python3 ~/.config/opencode/skills/htipmp-worklog/scripts/htipmp.py setup --username <user>
python3 ~/.config/opencode/skills/htipmp-worklog/scripts/htipmp.py list
python3 ~/.config/opencode/skills/htipmp-worklog/scripts/htipmp.py save --task <id> --content "..." --hours 8
```

Use only with your own authorized account. Credentials stay on your machine. MIT licensed.

**Disclaimer**: This is an unofficial personal project. It is **not affiliated with, authorized by, endorsed by, or in any way connected to** Haitai (htipmp), its operating company, or the author's employer. Use it only if you are an authorized user and doing so complies with your organization's rules and applicable law. You assume all risk and responsibility for any consequences arising from its use; the author provides the software "as is", without warranty of any kind, and accepts no liability. Never commit credentials, cookies, or company data to this repository or any public channel.
