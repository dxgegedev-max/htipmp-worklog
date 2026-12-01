# htipmp 接口参考

记录脚本使用的接口，便于后续维护。站点地址：

```
http://ht.haitaiinc.com:1008/htipmp/
```

所有业务接口都是 `POST` 到统一的调度地址：

```
do?module=<module>&action=<Action>&method=execute
```

表单字段里必须带 `executeName=<方法名>`，其余为业务参数。返回值是 UTF-8 JSON（部分接口返回字符串或空）。

---

## 1. 登录

```
POST do?module=sys&action=Login&method=verifyUser
表单: userId=<用户名>&password=<密码>
返回: 302 -> do?module=sys&action=Login&method=mainpage
```

登录成功后 Cookie 中包含：

| Cookie | 含义 |
|---|---|
| `tokenId.htipmp` | 会话 token |
| `userid_<token>.htipmp` | 用户 id（如 759） |
| `roleid_<token>.htipmp` | 角色 id |
| `name_<token>.htipmp` | 姓名 |

用 `requests.Session` 保持 Cookie 即可，后续请求不需要手动带 token。

登录失败不会返回 JSON，而是返回登录页或错误提示；脚本以“是否 302 且存在 `userid_*` Cookie”判定成功。

---

## 2. 字典

```
module=ipmp&action=Main&method=execute
executeName=getSysDict
```

返回 755 条字典项，字段 `itemtype/itemcode/itemname`。常用：

| itemtype | 说明 |
|---|---|
| `extaskstatus` | 工程任务状态：6 已下达、7 执行中、8 执行完毕 |
| `taskstatus` | 通用任务状态：1 创建中、2 发布、3 执行、4 暂停、5 完成、9 作废 |

---

## 3. 工程任务（我的工程任务）

列表：

```
module=ipmp.expjmg&action=Exworklog&method=execute
executeName=taskDate
```

返回当前用户的工程任务数组，关键字段：

| 字段 | 说明 |
|---|---|
| `id` | 任务 id，如 `206638` |
| `taskcontent` | 任务内容 |
| `projectid` | 项目 id |
| `projectname` | 项目名称 |
| `taskstatus` | 工程任务状态（见 `extaskstatus`） |
| `tasktype` | 任务类型（工程任务通常为 `1`） |
| `planenddate` | 计划完成日期（`yyyyMMdd`） |
| `progress` | 进度百分比 |

日志类型：

```
module=ipmp.expjmg&action=Logdetails&method=execute
executeName=getXytpe
参数: tasktype=<任务类型>
```

工程任务（`tasktype=1`）返回 20 余种“工程实施/其他/学习”类型，例如：

| id | 名称 |
|---|---|
| 1 | 工程实施-系统维护（默认） |
| 16 | 工程实施-实施指导 |
| 6 | 工程实施-需求调研 |
| 19 | 工程实施-客户沟通 |
| 15 | 工程实施-培训 |
| 8 | 工程实施-系统调试安装 |
| 13 | 工程实施-程序开发调试 |
| 3 | 其他-会议讨论 |

计划完成日期：

```
module=ipmp.expjmg&action=Logdetails&method=execute
executeName=getTaskPlanEndDate
参数: taskid=<任务id>
```

当日已写工时：

```
module=ipmp.expjmg&action=Logdetails&method=execute
executeName=logshours
参数: logdate=yyyy-MM-dd&id=
```

返回数字字符串，表示该日期已记录的工时合计。

项目保存校验：

```
module=ipmp.expjmg&action=Engineissuetask&method=execute
executeName=checkPJsave
参数: projectid=<项目id>&logdate=yyyy-MM-dd
```

返回 `{"result": true/false, "desc": "..."}`，用于检测合同/人员与项目是否匹配。

工程日志列表：

```
module=ipmp.expjmg&action=Exworklog&method=execute
executeName=logDetails
参数: logdate=yyyy-MM-dd&begintimeEnd=yyyy-MM-dd
```

注意：该接口会返回当前用户的日志（包含研发任务日志），脚本按任务归属修正来源。

---

## 4. 研发任务（我的任务）

列表：

```
module=ipmp.my&action=Issuetask&method=execute
executeName=issuetask
参数: filter=<JSON>&pageNum=1&rowNum=200&checkflag=my
```

`filter` 示例：

```json
{"fromcode":"1","sorttype":"01","datetype":"20","taskstatus":"创建,发布,执行"}
```

返回研发任务数组，关键字段 `id`、`taskcontent`、`projectid`、`taskstatus`、`tasktype`（如 `t090`）。

日志类型：

```
module=ipmp.my&action=Worklog&method=execute
executeName=getXytpe
参数: tasktype=<t0xx>
```

研发任务类型名称为“开发/功能测试/管理/问题排查”等。

---

## 5. 日志标签

```
module=ipmp.my&action=Worklog&method=execute
executeName=getLabels
参数: projectid=<项目id>&issueid=<问题id，可空>&taskid=<任务id>
```

返回项目/任务标签，用于组装保存 payload：

| 字段 | 说明 |
|---|---|
| `projectlabel` | 项目名称 |
| `projecttype` | 项目类型（工程任务常为空） |
| `procode` | 项目编号（工程任务常为空） |
| `prorange` | 项目范围 |
| `projectstage` | 项目阶段 |
| `tasklabel` | 任务标题 |
| `issuelabel` | 问题标题 |
| `tasktype` | 任务类型 |

---

## 6. 保存日志

工程任务：

```
module=ipmp.expjmg&action=Logdetails&method=execute
executeName=saveLog
表单: check=&data=<JSON 字符串>
```

研发任务：

```
module=ipmp.my&action=Worklog&method=execute
executeName=saveLog
表单: check=&data=<JSON 字符串>
```

`data` 关键字段：

```json
{
  "taskid": "206638",
  "projectid": "12050",
  "issueid": "",
  "isovertimework": "0",
  "logdate": "2026-12-01",
  "xtype": "1",
  "projectlabel": "项目名称",
  "tasktitle": "任务标题",
  "taskcontent": "任务标题",
  "issuelabel": "任务/问题标题",
  "logcontent": "工作内容，支持 \n 换行",
  "normalhours": "8",
  "costtime": "8",
  "completepercent": "100",
  "tomorrowplan": "",
  "tomorrowplace": "",
  "logsource": "htipmp",
  "tasktype": "1",
  "procode": "",
  "projecttype": "",
  "projectstage": "",
  "prorange": ""
}
```

成功返回 `{"count": 1}`。

服务端校验：

- `logcontent` 不能为空；
- `logdate` 不能是未来日期；
- 敏感词校验（`ipmp.product` / `Util` / `checkSensitiveWord`）；
- 当日累计工时 ≤ 24；
- 工程任务还需通过 `checkPJsave`；
- 已完成出差报销的日期不能写。

---

## 7. 读取日志

研发日志（最近 4 条，新→旧）：

```
module=ipmp.my&action=Worklog&method=execute
executeName=mylogs
参数: simple=1
```

工程日志：

```
module=ipmp.expjmg&action=Exworklog&method=execute
executeName=logDetails
参数: logdate=<开始>&begintimeEnd=<结束>
```

关键字段：`id`、`logdate`、`taskid`、`projectid`、`xtype`、`costtime`、`normalhours`、`completepercent`、`logcontent`、`tomorrowplan`。

---

## 8. 删除日志

工程任务：

```
module=ipmp.expjmg&action=Logdetails&method=execute
executeName=delLog
参数: id=<日志id>&taskid=<任务id>&check=1
```

研发任务：

```
module=ipmp.my&action=Worklog&method=execute
executeName=delLog
参数: id=<日志id>&taskid=<任务id>&logdate=yyyy-MM-dd
```

成功返回 `{"count": 1}`。

---

## 9. 其他校验接口

| 用途 | 调用 |
|---|---|
| 日期是否被报销锁定 | `module=ipmp&action=Main`，`executeName=checklogdate`，参数 `logdate` |
| 敏感词 | `module=ipmp.product&action=Util`，`executeName=checkSensitiveWord`，参数 `logcontent` |
| 当日工时（研发） | `module=ipmp.my&action=Worklog`，`executeName=getTodayWorkHours`，参数 `logdate`、`id` |
| 当前用户 | `do?module=ipmp&action=Main&method=getUser`，或从 Cookie `name_*` 读取 |

---

## 10. 页面入口

| 页面 | 地址 |
|---|---|
| 首页 | `index.html` |
| 我的工程任务 | `do?module=ipmp.expjmg&action=Exworklog&method=gotoPage&page=exworklogmain` |
| 工程写日志 | `do?module=ipmp.expjmg&action=Logdetails&method=main&taskid=..&projectid=..&enginetaskflag=Y&enginetaskstatus=..&page=worklog` |
| 研发写日志 | `do?module=ipmp.my&action=Worklog&method=main&page=worklog&taskid=..&issueid=..&projectid=..&task=..` |

前端 JS 位置：

- `worklog/worklog.js`：研发日志表单与 `saveLog`
- `logdetails/worklog.js`：工程日志表单与 `saveLog`
- `exworklog/exworklogmain.js`：工程工作台（任务列表、日志列表、删除）
