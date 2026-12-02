# Changelog

本项目的版本记录，格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [1.0.1] - 2026-12-02

### Added

- README 增加「免责声明」：非官方项目，与平台及作者单位无关，使用风险自负、按现状提供、禁止提交凭证与公司数据
- 英文说明同步补充 Disclaimer

### Fixed

- Windows 一键安装：`irm | iex` 遇到脚本 BOM 解析失败，README 改用 `TrimStart([char]0xFEFF)` 并给出下载后运行方案
- `install.ps1`：git / pip 输出到 stderr 时会被 `$ErrorActionPreference=Stop` 中断
- `install.ps1`：`git clone` 失败时自动回退到 GitHub zip 下载

### Changed

- 版本号同步更新为 1.0.1（README 徽章、Agent 安装提示词、技能元数据、CLI）

## [1.0.0] - 2026-12-01

首个公开版本。

### Added

- 登录并保持 Cookie 会话（`sys/Login/verifyUser`）
- 工程任务列表（`ipmp.expjmg/Exworklog/taskDate`）与研发任务列表（`ipmp.my/Issuetask/issuetask`）
- 历史日志读取，用于生成当天日志草稿
- 日志保存，自动组装 `getLabels` 标签与 `saveLog` 请求
- 保存前校验：未来日期、出差报销锁定、敏感词、当日 24 小时上限、工程合同/人员匹配
- 日志类型查询（`getXytpe`），工程任务默认「系统维护」
- 当日日志查看与日志删除（工程/研发两套删除接口自动切换）
- 本地账号配置（`~/.config/opencode/htipmp.json`），支持环境变量覆盖
- `--json` 与 `--out` 输出，兼容 Windows PowerShell 中文解码问题
- `--dry-run` 预览，不产生写入
- Windows `install.ps1` 与 macOS/Linux `install.sh` 一键安装
- OpenCode / Claude Code Skill 入口
- 站点接口参考文档 `references/api.md`
