"""Build isolated research requests. Network access is opt-in via --send."""
import argparse
from datetime import datetime, timezone
import getpass
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

from assistant_tasks import ROOT, SCENARIOS, check, require, task

HOME = ROOT / ".local" / "assist"
MODEL = "gpt-5.4-mini-2026-03-17"
FULL = "gpt-5.4-2026-03-05"
ROLES = ("review", "challenge", "scout")
MAX_OUTPUT = 8192
RESERVE = 1_000_000  # micro-USD per in-flight or unaccounted call
MAX_REPLY = 1_000_000


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf8", newline="\n")


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf8")


def packet(role, spec, model=MODEL):
    instructions, evidence, schema = spec
    require(model in (MODEL, FULL), "没有该模型的计价配置")
    body = dict(model=model, store=False, service_tier="default",
                max_output_tokens=MAX_OUTPUT if model == MODEL else 16384,
                reasoning={"effort": "none" if model == MODEL else "medium"},
                instructions="用中文简明回答，只给出要求的字段，不调用外部工具。" + instructions,
                input=encode(evidence).decode("utf8"),
                text={"format": dict(type="json_schema", name=role, strict=True, schema=schema)})
    require(len(encode(body)) <= 24_000, "请求超过本地字节上限")
    return body


def price(usage, model=MODEL):
    # Standard text, ignoring any cache discount. Round up to integer micro-USD.
    require(isinstance(usage, dict), "用量缺失")
    i, o = usage.get("input_tokens"), usage.get("output_tokens")
    require(type(i) is int and type(o) is int and i >= 0 and o >= 0, "无法核算用量")
    if model == FULL:
        require(i <= 272_000 and o <= 16384, "超出已配置的标准短上下文计价范围")
        return (5*i + 30*o + 1)//2
    require(model == MODEL and i <= 400_000 and o <= MAX_OUTPUT, "无法核算用量")
    return (3*i + 18*o + 3)//4


def reserve(db, role, fingerprint, limit):
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS calls (
            id INTEGER PRIMARY KEY, month TEXT, role TEXT, fingerprint TEXT, micro_usd INTEGER,
            input_tokens INTEGER, output_tokens INTEGER)""")
        spent = db.execute("SELECT coalesce(sum(micro_usd),0) FROM calls WHERE month=?", (month,)).fetchone()[0]
        require(spent + RESERVE <= limit*1_000_000, "本地月预算不足以再预留 1 美元")
        return db.execute("INSERT INTO calls(month,role,fingerprint,micro_usd) VALUES(?,?,?,?)",
                          (month, role, fingerprint, RESERVE)).lastrowid


def api(key, body=None):
    client = http.client.HTTPSConnection("api.openai.com", timeout=90)
    try:
        headers = {"Authorization": "Bearer " + key}
        if body is None:
            client.request("GET", "/v1/models", headers=headers)
        else:
            client.request("POST", "/v1/responses", encode(body),
                           {**headers, "Content-Type": "application/json"})
        response = client.getresponse()
        if response.status != 200:
            raise ValueError(f"API HTTP {response.status}，未重试。请检查密钥、模型权限或账单")
        raw = response.read(MAX_REPLY + 1)
        require(len(raw) <= MAX_REPLY, "响应太大")
        data = json.loads(raw)
        require(isinstance(data, dict), "API 响应格式异常")
        return data
    finally:
        client.close()


def extract(data):
    if data.get("status") != "completed":
        reason = (data.get("incomplete_details") or {}).get("reason")
        if reason == "max_output_tokens":
            raise ValueError("输出达到上限，未生成完整答案")
        raise ValueError("API 未完整生成答案")
    messages = [item for item in data.get("output", []) if item.get("type") == "message"]
    require(len(messages) == 1 and messages[0].get("role") == "assistant", "响应消息数量或角色异常")
    parts = messages[0].get("content", [])
    require(len(parts) == 1 and parts[0].get("type") == "output_text", "模型拒答或未返回结构化文本")
    return json.loads(parts[0]["text"])


def paid(role, body, key, folder, limit):
    db = sqlite3.connect(HOME / "budget.sqlite")
    try:
        ticket = reserve(db, role, hashlib.sha256(encode(body)).hexdigest(), limit)
        result = api(key, body)
        model = body["model"]
        require(result.get("model") == model and result.get("service_tier") == "default",
                "模型或服务层级不符，保留预留金额")
        usage = result.get("usage")
        estimated = price(usage, model)
        with db:
            db.execute("UPDATE calls SET micro_usd=?,input_tokens=?,output_tokens=? WHERE id=?",
                       (estimated, usage["input_tokens"], usage["output_tokens"], ticket))
        reason = (result.get("incomplete_details") or {}).get("reason")
        dump(folder / "usage.json", dict(ticket=ticket, model=model, input_tokens=usage["input_tokens"],
                                         output_tokens=usage["output_tokens"], estimated_micro_usd=estimated,
                                         completed=result.get("status") == "completed",
                                         output_limit=reason == "max_output_tokens"))
        print(f"{role} {model} 用量估算 {estimated/1_000_000:.6f} 美元")
        return extract(result)
    finally:
        db.close()


def valid_key(key):
    return isinstance(key, str) and bool(re.fullmatch(r"sk-[A-Za-z0-9_-]{16,}", key))


def prompt_window(roles):
    import tkinter as tk
    from tkinter import ttk
    window = tk.Tk()
    window.title("Chronon · 一次性 API 密钥")
    window.resizable(False, False)
    panel = ttk.Frame(window, padding=18)
    panel.pack()
    ttk.Label(panel, text="OpenAI API · " + " / ".join(roles)).pack(anchor="w")
    details = ("只查询可见模型列表，不发起推理。密钥不写入文件。" if roles == ("models",) else
               f"仅用于本次 {len(roles)} 个请求，可能产生 API 费用。密钥不写入文件。")
    ttk.Label(panel, text=details).pack(pady=6)
    entry = ttk.Entry(panel, show="*", width=54)
    entry.pack(pady=8)
    notice = ttk.Label(panel, text="请粘贴单独一行新密钥，4 分钟后自动取消。")
    notice.pack(pady=4)
    value = []

    def submit(event=None):
        key = entry.get().strip()
        if not valid_key(key):
            notice.config(text="未读到有效格式。请仅粘贴密钥，或取消。")
            entry.delete(0, tk.END)
            return
        value.append(key)
        entry.delete(0, tk.END)
        window.destroy()

    ttk.Button(panel, text="运行", command=submit).pack(side="right")
    ttk.Button(panel, text="取消", command=window.destroy).pack(side="left")
    window.bind("<Return>", submit)
    window.bind("<Escape>", lambda event: window.destroy())
    window.after(240_000, window.destroy)
    entry.focus_set()
    window.mainloop()
    require(value, "本机输入已取消或超时，未发送请求")
    return value[0]


def key_for_session(roles, dialog):
    key = prompt_window(roles) if dialog else os.environ.get("OPENAI_API_KEY")
    if not key and not dialog and sys.stdin.isatty():
        key = getpass.getpass("OpenAI API Key (hidden): ")
    require(valid_key(key), "请在本机终端输入密钥或设置 OPENAI_API_KEY")
    return key


def read_answer(path):
    require(path.stat().st_size <= MAX_REPLY, "本地答案太大")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def render(role, answer, result, kind):
    """Plain text only. Model responses are untrusted data."""
    origin = {"example": "手写演示，未调用 API", "api": "API 输出，待复核", "import": "外部导入，待复核"}
    lines = [origin[kind], "", "本地检查", result["scope"]]
    if role == "review":
        for group, row in result["groups"].items():
            label = "一致" if row["agrees"] else "胜数错误"
            lines.append(f'{group}【{label}】B 较快 {row["b_wins"]}/{row["pairs"]} 组，答卷填 {row["reported"]} 组，'
                         f'平均每刻节省 {row["mean_saved_ms"]:+.3f} ms，整窗较快 {row["window_wins"]} 组')
        for i, item in enumerate(answer["findings"], 1):
            lines.extend(["", f'意见 {i}　' + "、".join(item["evidence"]), item["claim"],
                          "其他解释　" + item["alternative"], "复查办法　" + item["test"]])
    elif role == "challenge":
        lines.append(f'阈值 14 的已知最坏比　{result["model_bound"]:.8f}')
        for i, (case, row) in enumerate(zip(answer["cases"], result["scores"]), 1):
            if "error" in row:
                lines.extend(["", f'输入 {i}　拒绝计分，{row["error"]}'])
                continue
            pattern = " + ".join(f'({b["s"]}S {b["d"]}D)×{b["repeat"]}' for b in case["blocks"])
            lines.extend(["", f"输入 {i}　" + pattern, "设计理由　" + case["motive"],
                          f'本地计分　在线 {row["online_ns"]} ns，离线 {row["offline_ns"]} ns，'
                          f'比值 {row["ratio"]:.8f}，' + ("达到已知界" if row["reaches_bound"] else "未达到已知界")])
            lines.append("与归档相同　" + "、".join(row["matches"]) if row["matches"]
                         else "未与第 12 轮归档轨迹完全重合")
    else:
        for i, item in enumerate(answer["directions"], 1):
            lines.extend(["", f'方向 {i}　' + item["hypothesis"], "方法　" + item["method"],
                          "基线　" + item["baseline"], "必须保持　" + item["invariant"],
                          "实验　" + item["experiment"], "指标　" + item["metric"],
                          "推翻条件　" + item["falsifier"], "检索词　" + "、".join(item["search_terms"])])
    return "\n".join(lines) + "\n"


def list_models(key):
    reply = api(key)
    require(reply.get("object") == "list" and isinstance(reply.get("data"), list), "模型清单格式异常")
    models = []
    for item in reply["data"]:
        name = item.get("id")
        require(isinstance(name, str) and name.isprintable(), "无效模型 ID")
        models.append(dict(id=name, shutdown_date=item.get("shutdown_date")))
    models.sort(key=lambda item: item["id"])
    folder = Path(tempfile.mkdtemp(prefix="models-", dir=HOME))
    file = folder / "models.json"
    dump(file, dict(utc=datetime.now(timezone.utc).isoformat(), models=models))
    print(f"项目可见模型共 {len(models)} 条，未逐个验证推理。清单保存在 {file}")
    for row in models:
        end = row["shutdown_date"]
        print(row["id"], f"（计划停用 {end}）" if end else "")


def run(args):
    roles = ROLES if args.role == "all" else (args.role,)
    require(not args.dialog or args.send, "--dialog 仅用于 --send")
    require(not args.check or len(roles) == 1, "--check 每次仅检查一个角色")
    require(args.scenario is None or "review" in roles, "--scenario 仅用于 review 或 all")
    require(args.topic is None or "scout" in roles, "--topic 仅用于 scout 或 all")
    require(not args.demo or not (args.scenario or args.topic), "内置样例仅匹配默认任务")
    require(args.profile == "mini" or not (args.demo or args.check or args.role == "models"),
            "模型配置仅适用于预览或模型推理")
    if args.role == "models":
        require(not args.demo and not args.check, "models 只支持清单查询")
        if args.send:
            HOME.mkdir(parents=True, exist_ok=True)
            list_models(key_for_session(roles, args.dialog))
        else:
            print("GET https://api.openai.com/v1/models  仅预览，加 --send 查询清单。")
        return
    kind = "api" if args.send else "example" if args.demo else "import" if args.check else "preview"
    HOME.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=kind+"-", dir=HOME))
    print(f"{kind}  {folder}", flush=True)
    jobs = []
    for role in roles:
        spec = task(role, args.scenario if role == "review" else None, args.topic if role == "scout" else None)
        profiles = ("mini", "full") if args.profile == "pair" else (args.profile,)
        for profile in profiles:
            body = packet(role, spec, MODEL if profile == "mini" else FULL)
            path = folder / (f"{role}-{profile}" if len(profiles)>1 else role)
            path.mkdir()
            dump(path / "request.json", body)
            print(f"{role}  {profile}  {len(encode(body))} bytes")
            jobs.append((role, spec, body, path))
    if kind == "preview":
        print("仅生成请求。--demo 可离线验证，--send 才调用 API。")
        return
    if args.send:
        key = key_for_session(tuple(path.name for _, _, _, path in jobs), args.dialog)
    failed = []
    for role, spec, body, path in jobs:
        if args.send:
            answer = paid(role, body, key, path, args.monthly_usd)
        else:
            answer = read_answer(args.check or ROOT / "examples" / "assist" / (role + ".json"))
        dump(path / "answer.json", answer)
        try:
            result = check(role, spec, answer)
        except ValueError as error:
            failed.append(f"{role} 校验失败，{error}")
            continue
        dump(path / "checks.json", result)
        (path / "report.txt").write_text(render(role, answer, result, kind), encoding="utf8")
        print(f"{role}  {path / 'report.txt'}")
        if role == "review" and any(not g["agrees"] for g in result["groups"].values()):
            failed.append("模型报告的胜数与本地数据不符，已保留对照")
        if role == "challenge" and any("error" in s for s in result["scores"]):
            failed.append("存在无效轨迹，已单独记录，其余轨迹已计分")
    require(not failed, "。".join(failed))


def parser():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("role", choices=(*ROLES, "all", "models"), nargs="?", default="all")
    p.add_argument("--scenario", choices=SCENARIOS, help="第 44 轮盲审负载，默认 sync-1")
    p.add_argument("--topic", help="自定义研究问题，仅供 scout 使用")
    p.add_argument("--dialog", action="store_true", help="在本机弹出掩码密钥输入框，仅本次使用")
    p.add_argument("--profile", choices=("mini", "full", "pair"), default="mini",
                   help="mini 使用 GPT-5.4 mini，full 使用 GPT-5.4，pair 独立运行两者")
    p.add_argument("--monthly-usd", type=int, default=180, metavar="1..200",
                   help="本地 UTC 月估算预算，默认 180 美元")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--send", action="store_true", help="向 OpenAI 发送请求，可能产生费用")
    action.add_argument("--demo", action="store_true", help="只用仓库内手写样例")
    action.add_argument("--check", type=Path, help="离线校验一个助手的 JSON 答案")
    return p


def main():
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    args = parser().parse_args()
    try:
        require(1 <= args.monthly_usd <= 200, "本地预算范围为 1–200 美元")
        run(args)
    except (json.JSONDecodeError, UnicodeError):
        print("无效的 JSON 或文本编码。", file=sys.stderr)
        return 1
    except ValueError as err:
        print(str(err), file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error, http.client.HTTPException, EOFError, TypeError, KeyError, AttributeError) as err:
        print(f"运行中断，未自动重试 ({type(err).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
