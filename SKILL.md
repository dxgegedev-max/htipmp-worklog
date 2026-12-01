---
name: htipmp-worklog
description: 海泰项目管理一体化平台（htipmp，http://ht.haitaiinc.com:1008/htipmp/）每日工作日志自动化。登录获取 Cookie，列出“我的工程任务/我的任务”，选择任务，读取历史日志生成或使用用户给定内容，校验工时与日期后保存日志，并支持查看/删除当天日志。Use when the user asks to 写日志、记日志、填日志、今日日志、工作日报、海泰项目管理平台、htipmp，或要求根据历史日志自动生成今天的工作日志。
license: MIT
metadata:
  version: "1.0.0"
---

# 海泰项目管理平台工作日志

通过本地 Python 脚本调用网站表单接口，完成“登录 → 选任务 → 生成内容 → 保存日志”的完整流程。

本技能默认安装在 OpenCode 技能目录，脚本路径：

```powershell
$S = "$env:USERPROFILE\.config\opencode\skills\htipmp-worklog\scripts\htipmp.py"
```

其他客户端（Claude Code 等）安装到各自 skills 目录时，把 `$S` 换成对应的 `scripts/htipmp.py` 路径即可。

所有命令在 PowerShell 中执行。脚本会自己登录并保持 Cookie，不需要手动处理 Cookie。

---

## 1. 首次使用：确认账号

先运行：

```powershell
python $S doctor
```

- 输出 `配置: ... (已存在)` 且 `密码: 已配置`：直接进入每日流程。
- 提示“缺少用户名/密码”：向用户询问用户名和密码，然后执行：

```powershell
python $S setup --username <用户名> --password <密码> --hours 8
```

- 也可以只传用户名，让脚本交互式询问密码（不会回显）：

```powershell
python $S setup --username <用户名>
```

配置保存在 `%USERPROFILE%\.config\opencode\htipmp.json`，包含明文密码。若用户不希望保存密码，可删除该文件，改用环境变量 `HTIPMP_USER` / `HTIPMP_PASSWORD`。

**不要把密码写进 SKILL.md、项目文件或回复中。** 用户在本对话中提供过密码时，只在 `setup` 命令中使用，不要在最终答复里重复。

---

## 2. 每日流程

### 第 1 步：列出任务

```powershell
python $S list
```

输出包含来源（工程/研发）、任务 ID、状态、进度、计划完成时间、项目和任务名。

选择规则：

1. 用户明确说了任务 ID：直接使用。
2. 只有一个“执行中”的任务：默认使用它，并在确认摘要中说明。
3. 有多个任务：把任务列表展示给用户，请用户选择编号或任务 ID。
4. 如果用户要写的是已完成/已作废任务，先提醒；用户确认后再用 `--all` 或 `--source` 指定。

只列工程任务或研发任务：

```powershell
python $S list --source eng
python $S list --source rnd
python $S list --source rnd --all
```

### 第 2 步：准备日志内容

**用户已经给出内容**：直接使用，不要擅自改写；只做必要的格式整理。

**用户没有给出内容**：读取该任务最近的历史日志，再生成今天的草稿：

```powershell
python $S --json history --task <任务ID> --days 14
```

生成要求：

- 参考历史日志的粒度、语气和分行方式，通常 2~4 行，每行一件事。
- 不要照抄历史日期或原句；结合用户今天实际做的事进行归纳。
- 历史日志不足以判断今天做了什么时，向用户确认，不要凭空编造。
- 把草稿展示给用户，允许用户修改后再保存。

### 第 3 步：确定参数

| 参数 | 默认值 | 说明 |
|---|---|---|
| 日期 | 今天 | 不允许未来日期；报销锁定的日期不能写 |
| 工时 | 8 小时 | 可在配置中改；当日累计不能超过 24 小时 |
| 完成率 | 任务当前进度，通常 100 | 0~100 |
| 日志类型 | 工程任务默认“系统维护” | 可用 `logtypes` 查看 |
| 明日计划 | 空 | 用户提供才填 |

查看任务可用的日志类型：

```powershell
python $S logtypes --task <任务ID>
```

### 第 4 步：保存前确认

把下面信息汇总给用户，问“确认保存吗？”：

- 任务（ID + 名称）
- 项目
- 日期
- 工时
- 完成率
- 日志类型
- 工作内容（完整多行）
- 明日计划（如有）

**除非用户明确说“直接保存”“不用确认”“你看着办”，否则不要跳过确认。**

### 第 5 步：保存

单行内容：

```powershell
python $S save --task <任务ID> --content "工作内容" --hours 8
```

多行内容用 PowerShell here-string：

```powershell
$content = @"
第一件事
第二件事
第三件事
"@
python $S save --task <任务ID> --content $content --hours 8
```

指定日期、进度、类型：

```powershell
python $S save --task <任务ID> --content "..." --date 2026-12-01 --hours 8 --progress 100 --xtype 系统维护
```

先预览、不保存：

```powershell
python $S save --task <任务ID> --content "..." --hours 8 --dry-run
```

保存成功后脚本会输出日志 ID。随后验证：

```powershell
python $S today
```

把“已保存 + 日志 ID + 任务/日期/工时/内容摘要”回复给用户。

### 第 6 步：修正错误

如果内容写错、工时写错或重复保存：

```powershell
python $S today
python $S delete --id <日志ID> --task <任务ID>
```

删除是真实删除，执行前必须让用户确认。删除成功后可以重新保存正确内容。

---

## 3. 命令速查

```powershell
python $S doctor                                  # 检查配置/登录/今日状态
python $S list                                    # 工程 + 研发进行中任务
python $S list --source eng                       # 只看工程任务
python $S list --source rnd --all                 # 研发任务含已完成/作废
python $S history --task <ID> --days 14           # 历史日志
python $S today                                   # 今天已写日志
python $S logtypes --task <ID>                    # 可用日志类型
python $S save --task <ID> --content "..." --hours 8
python $S save ... --dry-run                      # 只校验预览
python $S delete --id <日志ID> --task <ID>        # 删除错误日志
python $S list --json --out "$env:TEMP\htipmp.json"   # 写 UTF-8 JSON 文件
```

`--json` 可以写在子命令前或后，例如：

```powershell
python $S --json list
python $S list --json
```

**在 Windows PowerShell 里读取 JSON 时使用 `--out`**：PowerShell 5.1 会用 GBK 解码子进程输出，直接管道解析会把中文截断成非法 JSON。让脚本写文件，再用 UTF-8 读取即可：

```powershell
python $S list --json --out "$env:TEMP\htipmp-list.json"
$data = Get-Content "$env:TEMP\htipmp-list.json" -Raw -Encoding UTF8 | ConvertFrom-Json
```

`save` 同理，可用 `--out` 拿到 `log_id`：

```powershell
python $S save --task 206638 --content "..." --json --out "$env:TEMP\htipmp-save.json"
$result = Get-Content "$env:TEMP\htipmp-save.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$result.log_id
```

---

## 4. 安全与边界

- 不写未来日期的日志。
- 当日累计工时超过 24 小时时，脚本会拒绝保存。
- 出差报销已锁定的日期，脚本会拒绝保存。
- 日志内容会经过敏感词校验；命中时按脚本提示修改。
- 不伪造用户没有做的工作。历史日志只用于生成草稿，最终内容由用户确认。
- 登录失败一次就停下来询问用户，不要反复尝试密码，避免账号被锁。
- 不在聊天、文件、提交记录中暴露密码。
- 删除日志前必须得到用户明确确认。

---

## 5. 故障排查

| 现象 | 处理 |
|---|---|
| `缺少 requests` | `python -m pip install requests` |
| `缺少用户名/密码` | 执行 `setup`，或设置 `HTIPMP_USER` / `HTIPMP_PASSWORD` |
| 登录失败 | 让用户确认密码；重新 `setup`；不要连续重试 |
| 找不到任务 | `list --all` 或 `list --source rnd --all` 查看全部任务 |
| 工程任务列表为空 | 用 `list --source rnd` 查看研发任务 |
| 保存提示超过 24 小时 | 减少本次工时，或换日期 |
| 保存提示日期锁定 | 该日期已完成出差报销，换日期 |
| 保存提示包含敏感词 | 按提示换词；实测“医院”是敏感词，历史日志里的“安定医院”需改为“安定院区/安定项目”等 |
| 保存提示合同/人员不匹配 | 该项目当前不能写日志，需要联系项目负责人 |
| 删除失败 | 确认日志 ID 和任务 ID 是否匹配；工程日志与研发日志的删除接口不同，脚本会自动尝试 |

---

## 6. 接口参考

维护脚本或排查接口时见 [`references/api.md`](references/api.md)。
