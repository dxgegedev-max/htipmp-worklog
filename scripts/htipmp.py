#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""海泰项目管理平台（htipmp）工作日志自动化 CLI。

仅供个人授权账号使用。所有写操作（save/delete）都会先做校验，
并支持 --dry-run 预览。
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import getpass
import io
import json
import os
import sys
import urllib.parse

__version__ = "1.0.1"

try:
    import requests
except ImportError:  # pragma: no cover
    sys.stderr.write("缺少 requests 依赖，请先执行: python -m pip install requests\n")
    raise SystemExit(2)

DEFAULT_BASE = "http://ht.haitaiinc.com:1008/htipmp/"
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".config", "opencode", "htipmp.json")
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

ENG_MODULE = "ipmp.expjmg"
ENG_ACTION_LIST = "Exworklog"
ENG_ACTION_LOG = "Logdetails"
RND_MODULE = "ipmp.my"
RND_ACTION_TASK = "Issuetask"
RND_ACTION_LOG = "Worklog"

# R&D 任务状态里不需要展示的：完成 / 作废 / 暂停
RND_HIDDEN_STATUS = {"4", "5", "9"}


def _today() -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d")


def _date_add(days: int) -> str:
    return (_dt.datetime.now() + _dt.timedelta(days=days)).strftime("%Y-%m-%d")


def _short(value, width: int = 42) -> str:
    text = "" if value is None else str(value).replace("\r", " ").replace("\n", " / ")
    if len(text) <= width:
        return text
    return text[: width - 1] + "…"


def _to_float(value, default=0.0) -> float:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def _to_int(value, default=0) -> int:
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def _fmt_date(value) -> str:
    text = "" if value is None else str(value).strip()
    if len(text) >= 8 and text[:8].isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
    return text


def load_config() -> dict:
    cfg = {}
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                cfg = json.load(fh)
        except Exception:
            cfg = {}
    if os.environ.get("HTIPMP_BASE"):
        cfg["base"] = os.environ["HTIPMP_BASE"]
    if os.environ.get("HTIPMP_USER"):
        cfg["username"] = os.environ["HTIPMP_USER"]
    if os.environ.get("HTIPMP_PASSWORD"):
        cfg["password"] = os.environ["HTIPMP_PASSWORD"]
    return cfg


def save_config(cfg: dict) -> None:
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_PATH)
    try:
        os.chmod(CONFIG_PATH, 0o600)
    except OSError:
        pass


class HtError(RuntimeError):
    pass


class Ht:
    def __init__(self, base: str, username: str, password: str):
        self.base = base.rstrip("/") + "/"
        self.username = username
        self.password = password
        self.http = requests.Session()
        self.http.headers.update({"User-Agent": UA, "Referer": self.base + "index.html"})
        self.logged_in = False
        self._dicts = None
        self._eng_tasks = None
        self._rnd_tasks = None

    # ---------- auth / transport ----------

    def login(self) -> None:
        resp = self.http.post(
            self.base + "do?module=sys&action=Login&method=verifyUser",
            data={"userId": self.username, "password": self.password},
            allow_redirects=False,
            timeout=30,
        )
        location = resp.headers.get("Location", "")
        has_user_cookie = any(name.startswith("userid_") for name in self.http.cookies.keys())
        if resp.status_code not in (301, 302, 303) or not (has_user_cookie or "mainpage" in location):
            message = ""
            try:
                message = resp.content.decode("utf-8", errors="replace")
            except Exception:
                pass
            raise HtError(
                "登录失败，请检查用户名/密码或网络。"
                + ((" 服务端返回: " + message[:200]) if message else "")
            )
        self.logged_in = True
        self._dicts = None
        self._eng_tasks = None
        self._rnd_tasks = None

    def _ensure_login(self) -> None:
        if not self.logged_in:
            self.login()

    def execute(self, module: str, action: str, name: str, params: dict | None = None, retry: bool = True):
        self._ensure_login()
        data = dict(params or {})
        data["executeName"] = name
        url = self.base + f"do?module={module}&action={action}&method=execute"
        resp = self.http.post(url, data=data, timeout=60)
        text = resp.content.decode("utf-8", errors="replace")
        if ("Token已过期" in text) or ("请重新登录" in text):
            if retry:
                self.logged_in = False
                self.login()
                return self.execute(module, action, name, params, retry=False)
            raise HtError("登录状态已过期，请重新登录。")
        if not text.strip():
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise HtError(f"接口返回不是 JSON（{module}/{action}/{name}）: {text[:200]}") from exc

    # ---------- dict / user ----------

    def dicts(self) -> dict:
        if self._dicts is None:
            rows = self.execute("ipmp", "Main", "getSysDict") or []
            mapping: dict[str, dict[str, str]] = {}
            for row in rows:
                key = row.get("itemtype") or ""
                if key == "toptype":
                    key = "dictmemo"
                mapping.setdefault(key, {})[str(row.get("itemcode", ""))] = row.get("itemname", "")
            self._dicts = mapping
        return self._dicts

    def status_text(self, code, eng: bool = False) -> str:
        key = "extaskstatus" if eng else "taskstatus"
        text = self.dicts().get(key, {}).get(str(code))
        return text or (f"状态{code}" if code not in (None, "") else "")

    def whoami(self) -> dict:
        self._ensure_login()
        info = {}
        try:
            resp = self.http.post(self.base + "do?module=ipmp&action=Main&method=getUser", timeout=30)
            if resp.content.strip():
                info = json.loads(resp.content.decode("utf-8", errors="replace"))
        except Exception:
            pass
        for name in ("name", "login", "userid", "employeeno", "department", "roleid"):
            for cookie in self.http.cookies:
                if cookie.name.startswith(name + "_"):
                    info.setdefault(name, urllib.parse.unquote(cookie.value))
                    break
        return info

    # ---------- task lists ----------

    def eng_tasks(self) -> list[dict]:
        if self._eng_tasks is None:
            rows = self.execute(ENG_MODULE, ENG_ACTION_LIST, "taskDate") or []
            out = []
            for row in rows:
                out.append(
                    {
                        **row,
                        "_source": "eng",
                        "_id": str(row.get("id", "")),
                        "_projectid": str(row.get("projectid", "")),
                        "_issueid": str(row.get("issueid", "") or ""),
                        "_title": row.get("taskcontent") or row.get("tasktitle") or "",
                        "_project": row.get("projectname") or row.get("plabel") or "",
                        "_status": str(row.get("taskstatus", "")),
                    }
                )
            self._eng_tasks = out
        return self._eng_tasks

    def rnd_tasks(self) -> list[dict]:
        if self._rnd_tasks is None:
            flt = {
                "fromcode": "1",
                "sorttype": "01",
                "datetype": "20",
                "taskstatus": "创建,发布,执行",
            }
            rows = self.execute(
                RND_MODULE,
                RND_ACTION_TASK,
                "issuetask",
                {
                    "filter": json.dumps(flt, ensure_ascii=False),
                    "pageNum": 1,
                    "rowNum": 200,
                    "checkflag": "my",
                },
            ) or []
            out = []
            for row in rows:
                out.append(
                    {
                        **row,
                        "_source": "rnd",
                        "_id": str(row.get("id", "")),
                        "_projectid": str(row.get("projectid", "")),
                        "_issueid": str(row.get("issueid", "") or ""),
                        "_title": row.get("taskcontent") or row.get("tasktitle") or "",
                        "_project": row.get("plabel") or row.get("issuepjlabel") or "",
                        "_status": str(row.get("taskstatus", "")),
                    }
                )
            self._rnd_tasks = out
        return self._rnd_tasks

    def all_tasks(self) -> list[dict]:
        return self.eng_tasks() + self.rnd_tasks()

    def find_task(self, task_id: str, source: str | None = None) -> dict:
        candidates = []
        if source in (None, "", "all", "eng"):
            candidates += self.eng_tasks()
        if source in (None, "", "all", "rnd"):
            candidates += self.rnd_tasks()
        for task in candidates:
            if str(task.get("_id")) == str(task_id):
                return task
        raise HtError(f"未找到任务 {task_id}，请先运行 list 查看可用任务。")

    def task_view(self, task: dict, index: int | None = None) -> dict:
        eng = task["_source"] == "eng"
        return {
            "index": index,
            "source": "工程" if eng else "研发",
            "source_key": task["_source"],
            "id": task["_id"],
            "title": task["_title"],
            "project": task["_project"],
            "projectid": task["_projectid"],
            "issueid": task["_issueid"],
            "status": task["_status"],
            "status_text": task.get("displaystatus") or self.status_text(task["_status"], eng=eng),
            "progress": task.get("progress", ""),
            "planenddate": _fmt_date(task.get("planenddate", "")),
            "tasktype": task.get("tasktype", ""),
            "tasktypedesc": task.get("tasktypedesc", ""),
        }

    # ---------- labels / log types ----------

    def labels(self, task: dict) -> dict:
        return self.execute(
            RND_MODULE,
            RND_ACTION_LOG,
            "getLabels",
            {
                "projectid": task["_projectid"],
                "issueid": task["_issueid"],
                "taskid": task["_id"],
            },
        ) or {}

    def log_types(self, task: dict) -> list[dict]:
        labels = self.labels(task)
        tasktype = labels.get("tasktype") or task.get("tasktype") or ("1" if task["_source"] == "eng" else "")
        if task["_source"] == "eng":
            rows = self.execute(ENG_MODULE, ENG_ACTION_LOG, "getXytpe", {"tasktype": tasktype}) or []
        else:
            rows = self.execute(RND_MODULE, RND_ACTION_LOG, "getXytpe", {"tasktype": tasktype}) or []
        out = []
        for row in rows:
            out.append(
                {
                    "id": str(row.get("id", "")),
                    "prefix": row.get("prefixname", ""),
                    "name": row.get("typename", ""),
                    "label": f"{row.get('prefixname', '')}-{row.get('typename', '')}",
                }
            )
        return out

    def pick_xtype(self, task: dict, requested: str | None) -> tuple[str, str]:
        types = self.log_types(task)
        if requested:
            req = str(requested).strip()
            for item in types:
                if item["id"] == req:
                    return item["id"], item["label"]
            for item in types:
                if req == item["name"] or req == item["label"] or req in item["label"]:
                    return item["id"], item["label"]
            raise HtError(f"找不到日志类型“{requested}”。可用类型: " + "；".join(f"{i['id']}={i['label']}" for i in types))
        if not types:
            raise HtError("没有获取到可用的日志类型。")

        if task["_source"] == "eng":
            # 工程实施默认“系统维护”，与历史日志保持一致
            for item in types:
                if item["name"] == "系统维护":
                    return item["id"], item["label"]
            return types[0]["id"], types[0]["label"]

        code = str(task.get("tasktype", ""))
        wanted = {
            "t010": "开发",
            "t020": "开发",
            "t070": "功能测试",
            "t090": "管理",
            "t040": "问题排查",
        }.get(code, "")
        if wanted:
            for item in types:
                if item["name"] == wanted:
                    return item["id"], item["label"]
        return types[0]["id"], types[0]["label"]

    # ---------- logs ----------

    def eng_logs(self, start: str, end: str) -> list[dict]:
        rows = self.execute(
            ENG_MODULE,
            ENG_ACTION_LIST,
            "logDetails",
            {"logdate": start, "begintimeEnd": end},
        ) or []
        for row in rows:
            row["_source"] = "eng"
        return rows

    def rnd_logs(self) -> list[dict]:
        rows = self.execute(RND_MODULE, RND_ACTION_LOG, "mylogs", {"simple": "1"}) or []
        for row in rows:
            row["_source"] = "rnd"
        return rows

    def day_logs(self, start: str, end: str) -> list[dict]:
        rows = self.eng_logs(start, end)
        seen = {str(row.get("id")) for row in rows}
        for row in self.rnd_logs():
            logdate = str(row.get("logdate", ""))
            if start <= logdate <= end and str(row.get("id")) not in seen:
                rows.append(row)
        # 工程工作台的 logDetails 会返回该用户的全部日志，
        # 这里按任务归属修正来源，方便后续选择删除接口。
        eng_ids = {task["_id"] for task in self.eng_tasks()}
        rnd_ids = {task["_id"] for task in self.rnd_tasks()}
        for row in rows:
            task_id = str(row.get("taskid", ""))
            if task_id in eng_ids:
                row["_source"] = "eng"
            elif task_id in rnd_ids:
                row["_source"] = "rnd"
        rows.sort(key=lambda r: (str(r.get("logdate", "")), str(r.get("id", ""))), reverse=True)
        return rows

    def hours_before(self, task: dict, date: str) -> float:
        if task["_source"] == "eng":
            value = self.execute(ENG_MODULE, ENG_ACTION_LOG, "logshours", {"logdate": date, "id": ""})
            return _to_float(value, 0.0)
        res = self.execute(RND_MODULE, RND_ACTION_LOG, "getTodayWorkHours", {"logdate": date, "id": ""})
        if isinstance(res, dict):
            return _to_float(res.get("totalhours"), 0.0)
        return _to_float(res, 0.0)

    def check_date(self, date: str) -> None:
        if date > _today():
            raise HtError("不能写未来日期的日志。")
        res = self.execute("ipmp", "Main", "checklogdate", {"logdate": date}) or {}
        if _to_int(res.get("count") if isinstance(res, dict) else 0) > 0:
            raise HtError("该日期已完成出差报销，不能新增或修改日志。")

    def check_sensitive(self, content: str) -> None:
        try:
            res = self.execute("ipmp.product", "Util", "checkSensitiveWord", {"logcontent": content})
        except HtError:
            return
        if isinstance(res, dict) and res.get("result"):
            words = "、".join(str(x) for x in (res.get("detectedWords") or []))
            raise HtError(f"日志内容包含敏感词：{words}")

    def check_project(self, task: dict, date: str) -> None:
        if task["_source"] != "eng":
            return
        res = self.execute(
            ENG_MODULE,
            "Engineissuetask",
            "checkPJsave",
            {"projectid": task["_projectid"], "logdate": date},
        )
        if isinstance(res, dict) and res.get("result") is False:
            raise HtError(res.get("desc") or "该项目当前不能保存日志，请检查合同/人员匹配。")

    # ---------- mutations ----------

    def build_payload(
        self,
        task: dict,
        date: str,
        content: str,
        hours: float,
        progress: int,
        xtype: str,
        tomorrow: str,
        tomorrow_place: str,
    ) -> dict:
        labels = self.labels(task)
        title = labels.get("tasklabel") or task["_title"]
        project = labels.get("projectlabel") or task["_project"]
        issue_label = labels.get("issuelabel") or title
        return {
            "taskid": task["_id"],
            "projectid": task["_projectid"],
            "issueid": task["_issueid"],
            "isovertimework": "0",
            "logdate": date,
            "xtype": str(xtype),
            "projectlabel": project,
            "tasktitle": title,
            "taskcontent": title,
            "issuelabel": issue_label,
            "logcontent": content,
            "normalhours": str(hours),
            "costtime": str(hours),
            "completepercent": str(progress),
            "tomorrowplan": tomorrow or "",
            "tomorrowplace": tomorrow_place or "",
            "logsource": "htipmp",
            "tasktype": labels.get("tasktype") or task.get("tasktype", ""),
            "procode": labels.get("procode", ""),
            "projecttype": labels.get("projecttype", ""),
            "projectstage": labels.get("projectstage", ""),
            "prorange": labels.get("prorange", ""),
        }

    def save_log(self, task: dict, payload: dict) -> dict:
        if task["_source"] == "eng":
            return self.execute(
                ENG_MODULE,
                ENG_ACTION_LOG,
                "saveLog",
                {"check": "", "data": json.dumps(payload, ensure_ascii=False)},
            )
        return self.execute(
            RND_MODULE,
            RND_ACTION_LOG,
            "saveLog",
            {"check": "", "data": json.dumps(payload, ensure_ascii=False)},
        )

    def find_log_id(self, task: dict, date: str, content: str) -> str | None:
        if task["_source"] == "eng":
            rows = self.eng_logs(date, date)
        else:
            rows = self.rnd_logs()
        matches = [
            row
            for row in rows
            if str(row.get("taskid")) == task["_id"]
            and str(row.get("logdate")) == date
            and str(row.get("logcontent", "")) == content
        ]
        if not matches and rows:
            # 服务端偶尔会改写换行，退化为同日同任务的最新一条
            matches = [
                row
                for row in rows
                if str(row.get("taskid")) == task["_id"] and str(row.get("logdate")) == date
            ]
        if not matches:
            return None
        matches.sort(key=lambda row: _to_int(row.get("id"), 0), reverse=True)
        return str(matches[0].get("id"))

    def delete_log(self, log_id: str, task: dict, date: str) -> dict:
        if task["_source"] == "eng":
            return self.execute(
                ENG_MODULE,
                ENG_ACTION_LOG,
                "delLog",
                {"id": str(log_id), "taskid": task["_id"], "check": "1"},
            )
        return self.execute(
            RND_MODULE,
            RND_ACTION_LOG,
            "delLog",
            {"id": str(log_id), "taskid": task["_id"], "logdate": date},
        )


# ---------- CLI helpers ----------


def make_client(args) -> Ht:
    cfg = load_config()
    base = args.base or cfg.get("base") or DEFAULT_BASE
    username = args.username or cfg.get("username")
    password = args.password or cfg.get("password")
    if not username:
        raise HtError("缺少用户名。请执行 setup --username <用户名>，或设置 HTIPMP_USER。")
    if not password:
        raise HtError("缺少密码。请执行 setup --username <用户名>（会交互式输入密码），或设置 HTIPMP_PASSWORD。")
    client = Ht(base, username, password)
    client.login()
    return client


def print_tasks(client: Ht, tasks: list[dict]) -> None:
    views = [client.task_view(task, idx + 1) for idx, task in enumerate(tasks)]
    if not views:
        print("没有可展示的任务。")
        return
    header = f"{'#':<3} {'来源':<4} {'任务ID':<8} {'状态':<8} {'进度':<5} {'计划完成':<10} {'项目 / 任务'}"
    print(header)
    print("-" * 96)
    for v in views:
        progress = f"{v['progress']}%" if str(v["progress"]).strip() != "" else "-"
        print(
            f"{v['index']:<3} {v['source']:<4} {v['id']:<8} {v['status_text']:<8} "
            f"{progress:<5} {str(v['planenddate']):<10} {_short(v['project'], 28)} / {_short(v['title'], 44)}"
        )


def cmd_list(client: Ht, args) -> int:
    tasks: list[dict] = []
    if args.source in ("all", "eng"):
        tasks += client.eng_tasks()
    if args.source in ("all", "rnd"):
        rnd = client.rnd_tasks()
        if not args.all:
            rnd = [t for t in rnd if t["_status"] not in RND_HIDDEN_STATUS]
        tasks += rnd
    views = [client.task_view(task, idx + 1) for idx, task in enumerate(tasks)]
    if args.json:
        print(json.dumps(views, ensure_ascii=False, indent=2))
    else:
        print_tasks(client, tasks)
        if client.eng_tasks():
            print("\n提示：工程任务默认使用“工程实施”日志流程；研发任务使用“我的任务”日志流程。")
    return 0


def cmd_history(client: Ht, args) -> int:
    start = args.start or _date_add(-args.days)
    end = args.end or _today()
    rows = client.day_logs(start, end)
    if args.task:
        rows = [r for r in rows if str(r.get("taskid")) == str(args.task)]
    out = []
    for row in rows:
        out.append(
            {
                "id": str(row.get("id", "")),
                "source": row.get("_source", ""),
                "logdate": row.get("logdate", ""),
                "taskid": str(row.get("taskid", "")),
                "tasktitle": row.get("tasktitle") or row.get("taskcontent") or "",
                "project": row.get("projectlabel") or row.get("label") or "",
                "xtype": str(row.get("xtype", "")),
                "hours": row.get("costtime") or row.get("normalhours") or "",
                "progress": row.get("completepercent", ""),
                "content": row.get("logcontent", ""),
                "tomorrow": row.get("tomorrowplan", ""),
            }
        )
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        if not out:
            print(f"{start} 至 {end} 没有日志。")
        for item in out:
            print(f"[{item['logdate']}] 任务 {item['taskid']} | {_short(item['tasktitle'], 40)} | {item['hours']}h | 类型 {item['xtype']}")
            for line in str(item["content"]).splitlines():
                print("    " + line)
    return 0


def cmd_today(client: Ht, args) -> int:
    date = args.date or _today()
    rows = client.day_logs(date, date)
    total = 0.0
    for row in rows:
        total += _to_float(row.get("costtime"), 0.0)
    out = {
        "date": date,
        "total_hours": round(total, 2),
        "logs": [
            {
                "id": str(r.get("id", "")),
                "source": r.get("_source", ""),
                "taskid": str(r.get("taskid", "")),
                "tasktitle": r.get("tasktitle") or r.get("taskcontent") or "",
                "project": r.get("projectlabel") or "",
                "xtype": str(r.get("xtype", "")),
                "hours": r.get("costtime") or r.get("normalhours") or "",
                "progress": r.get("completepercent", ""),
                "content": r.get("logcontent", ""),
            }
            for r in rows
        ],
    }
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"{date} 已写日志 {len(rows)} 条，合计 {out['total_hours']} 小时。")
        for item in out["logs"]:
            print(f"  id={item['id']} 任务 {item['taskid']} {item['hours']}h {item['tasktitle']}")
            for line in str(item["content"]).splitlines():
                print("    " + line)
    return 0


def cmd_logtypes(client: Ht, args) -> int:
    task = client.find_task(args.task, args.source)
    items = client.log_types(task)
    labels = client.labels(task)
    out = {"task": client.task_view(task), "labels": labels, "types": items}
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"任务 {task['_id']} | {task['_title']}")
        print(f"项目: {task['_project']}")
        for item in items:
            print(f"  {item['id']:<4} {item['label']}")
    return 0


def cmd_save(client: Ht, args) -> int:
    task = client.find_task(args.task, args.source)
    date = args.date or _today()
    content = (args.content or "").strip()
    if not content:
        raise HtError("日志内容不能为空。")
    hours = args.hours
    if hours is None:
        cfg = load_config()
        hours = _to_float(cfg.get("default_hours"), 8.0)
    hours = _to_float(hours, 0.0)
    if hours <= 0:
        raise HtError("工时必须大于 0。")
    progress = _to_int(args.progress, -1)
    if progress < 0:
        progress = _to_int(task.get("progress"), 100)
    progress = max(0, min(100, progress))

    xtype, xtype_label = client.pick_xtype(task, args.xtype)

    # 校验：日期、敏感词、合同/人员、当日 24 小时上限
    client.check_date(date)
    client.check_sensitive(content)
    client.check_project(task, date)
    before = client.hours_before(task, date)
    if before + hours > 24:
        raise HtError(f"当日已有 {before:g} 小时，本次 {hours:g} 小时，合计超过 24 小时。")

    payload = client.build_payload(
        task,
        date,
        content,
        hours,
        progress,
        xtype,
        args.tomorrow or "",
        args.tomorrow_place or "",
    )

    result = {
        "ok": True,
        "dry_run": bool(args.dry_run),
        "task": client.task_view(task),
        "date": date,
        "hours": hours,
        "progress": progress,
        "xtype": xtype,
        "xtype_label": xtype_label,
        "content": content,
        "payload": payload,
        "hours_before": before,
        "log_id": None,
    }

    if args.dry_run:
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"[预览] 任务 {task['_id']} | {task['_title']}")
            print(f"[预览] 日期 {date} | 工时 {hours:g} | 进度 {progress}% | 类型 {xtype_label}")
            print(f"[预览] 当日已有 {before:g} 小时")
            print("[预览] 工作内容:")
            for line in content.splitlines():
                print("    " + line)
        return 0

    resp = client.save_log(task, payload)
    if not isinstance(resp, dict) or _to_int(resp.get("count"), 0) <= 0:
        desc = resp.get("desc") if isinstance(resp, dict) else str(resp)
        raise HtError(f"保存失败: {desc or '服务端未返回成功'}")

    log_id = client.find_log_id(task, date, content)
    result["log_id"] = log_id
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"已保存日志{'（id=' + log_id + '）' if log_id else ''}")
        print(f"任务: {task['_id']} {task['_title']}")
        print(f"日期: {date} | 工时: {hours:g} | 进度: {progress}% | 类型: {xtype_label}")
    return 0


def cmd_delete(client: Ht, args) -> int:
    task = client.find_task(args.task, args.source)
    date = args.date or _today()
    resp = client.delete_log(args.id, task, date)
    ok = isinstance(resp, dict) and _to_int(resp.get("count"), 0) > 0
    if not ok and task["_source"] == "eng":
        # 兜底：某些工程日志也可能走研发删除接口
        alt = client.execute(
            RND_MODULE,
            RND_ACTION_LOG,
            "delLog",
            {"id": str(args.id), "taskid": task["_id"], "logdate": date},
        )
        ok = isinstance(alt, dict) and _to_int(alt.get("count"), 0) > 0
    out = {"ok": ok, "id": args.id, "task": task["_id"], "date": date}
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"已删除日志 {args.id}" if ok else f"删除失败：日志 {args.id}（可能已删除或不允许删除）")
    return 0 if ok else 1


def cmd_doctor(client: Ht, args) -> int:
    cfg = load_config()
    info = client.whoami()
    eng = client.eng_tasks()
    rnd = [t for t in client.rnd_tasks() if t["_status"] not in RND_HIDDEN_STATUS]
    date = _today()
    today_logs = client.day_logs(date, date)
    total = sum(_to_float(r.get("costtime"), 0.0) for r in today_logs)
    out = {
        "config_path": CONFIG_PATH,
        "config_exists": os.path.exists(CONFIG_PATH),
        "password_configured": bool(cfg.get("password") or os.environ.get("HTIPMP_PASSWORD")),
        "base": client.base,
        "user": info,
        "eng_tasks": len(eng),
        "rnd_active_tasks": len(rnd),
        "today": date,
        "today_logs": len(today_logs),
        "today_hours": round(total, 2),
    }
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"配置: {CONFIG_PATH} ({'已存在' if out['config_exists'] else '未创建'})")
        print(f"密码: {'已配置' if out['password_configured'] else '未配置'}")
        print(f"登录: {info.get('login') or info.get('userId') or '成功'} ({info.get('name', '')})")
        print(f"任务: 工程 {len(eng)} 个，研发进行中 {len(rnd)} 个")
        print(f"今日: {date} 已写 {len(today_logs)} 条，合计 {out['today_hours']} 小时")
    return 0


def cmd_setup(args) -> int:
    cfg = load_config()
    username = args.username or cfg.get("username")
    if not username:
        raise HtError("请通过 --username 指定用户名。")
    password = args.password or cfg.get("password")
    if not password:
        password = getpass.getpass(f"请输入 {username} 的密码（不会回显）: ")
    if not password:
        raise HtError("密码不能为空。")
    cfg.update(
        {
            "base": args.base or cfg.get("base") or DEFAULT_BASE,
            "username": username,
            "password": password,
            "default_hours": args.hours if args.hours is not None else cfg.get("default_hours", 8),
        }
    )
    save_config(cfg)
    print(f"已保存到 {CONFIG_PATH}")
    # 立即验证一次
    client = Ht(cfg["base"], cfg["username"], cfg["password"])
    client.login()
    info = client.whoami()
    print(f"登录成功: {info.get('name') or info.get('login') or username}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="海泰项目管理平台（htipmp）工作日志自动化")
    parser.add_argument("--username", help="登录用户名（默认读取配置/环境变量）")
    parser.add_argument("--password", help="登录密码（默认读取配置/环境变量）")
    parser.add_argument("--base", help="站点根地址")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--out", help="同时把输出写入指定文件（UTF-8），方便 PowerShell 稳定读取")
    parser.add_argument("--version", action="version", version=f"htipmp-worklog {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--username", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    common.add_argument("--password", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    common.add_argument("--base", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    common.add_argument("--out", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    def add_json_flag(p):
        # 允许 --json 写在子命令后面，同时不覆盖主命令的取值
        p.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    p = sub.add_parser("setup", parents=[common], help="保存账号密码到本地配置")
    p.add_argument("--hours", type=float, help="默认工时（默认 8）")
    add_json_flag(p)
    p.set_defaults(func=lambda client, args: cmd_setup(args))

    p = sub.add_parser("doctor", parents=[common], help="检查配置、登录和今日状态")
    add_json_flag(p)
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("list", parents=[common], help="列出可用任务")
    p.add_argument("--source", choices=["all", "eng", "rnd"], default="all")
    p.add_argument("--all", action="store_true", help="包含已完成/作废的研发任务")
    add_json_flag(p)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("history", parents=[common], help="读取历史日志")
    p.add_argument("--task", help="只看某个任务")
    p.add_argument("--days", type=int, default=14)
    p.add_argument("--start", help="开始日期 yyyy-MM-dd")
    p.add_argument("--end", help="结束日期 yyyy-MM-dd")
    add_json_flag(p)
    p.set_defaults(func=cmd_history)

    p = sub.add_parser("today", parents=[common], help="查看指定日期已写日志")
    p.add_argument("--date", help="日期 yyyy-MM-dd，默认今天")
    add_json_flag(p)
    p.set_defaults(func=cmd_today)

    p = sub.add_parser("logtypes", parents=[common], help="查看任务可用的日志类型")
    p.add_argument("--task", required=True)
    p.add_argument("--source", choices=["eng", "rnd"])
    add_json_flag(p)
    p.set_defaults(func=cmd_logtypes)

    p = sub.add_parser("save", parents=[common], help="保存工作日志")
    p.add_argument("--task", required=True)
    p.add_argument("--source", choices=["eng", "rnd"])
    p.add_argument("--content", required=True, help="工作内容")
    p.add_argument("--date", help="日期 yyyy-MM-dd，默认今天")
    p.add_argument("--hours", type=float, help="工时，默认读取配置（8）")
    p.add_argument("--progress", type=int, help="完成率 0-100，默认任务进度")
    p.add_argument("--xtype", help="日志类型 id 或名称，默认工程=系统维护")
    p.add_argument("--tomorrow", default="", help="明日计划")
    p.add_argument("--tomorrow-place", default="", help="明日工作重点")
    p.add_argument("--dry-run", action="store_true", help="只校验并预览，不保存")
    add_json_flag(p)
    p.set_defaults(func=cmd_save)

    p = sub.add_parser("delete", parents=[common], help="删除错误日志")
    p.add_argument("--id", required=True, help="日志 id")
    p.add_argument("--task", required=True, help="任务 id")
    p.add_argument("--source", choices=["eng", "rnd"])
    p.add_argument("--date", help="日志日期 yyyy-MM-dd")
    add_json_flag(p)
    p.set_defaults(func=cmd_delete)

    return parser


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

    parser = build_parser()
    args = parser.parse_args(argv)
    json_mode = bool(getattr(args, "json", False))
    args.json = json_mode
    out_path = getattr(args, "out", None)

    def emit(text: str) -> None:
        sys.stdout.write(text)
        if out_path:
            try:
                parent = os.path.dirname(os.path.abspath(out_path))
                os.makedirs(parent, exist_ok=True)
                with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(text)
            except OSError as exc:
                sys.stderr.write(f"写入 --out 文件失败: {exc}\n")

    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            if args.command == "setup":
                rc = args.func(None, args)
            else:
                client = make_client(args)
                rc = args.func(client, args)
    except HtError as exc:
        message = f"错误: {exc}" if not json_mode else json.dumps(
            {"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2
        )
        emit(message + "\n")
        return 1
    except requests.RequestException as exc:
        message = f"网络请求失败: {exc}"
        if json_mode:
            message = json.dumps({"ok": False, "error": message}, ensure_ascii=False, indent=2)
        emit(message + "\n")
        return 1

    emit(buffer.getvalue())
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
