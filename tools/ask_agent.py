"""SNOWMART_AGENT に SQL（DATA_AGENT_RUN）で質問し、ツールの使い方と回答を表示する（講師の事前確認用）。

python3 tools/ask_agent.py -c <接続名> "質問" [--thread <thread_id> --parent <message_id>] [--role <ロール>]
"""
import argparse
import json
import subprocess
import time

p = argparse.ArgumentParser()
p.add_argument("question")
p.add_argument("-c", "--connection", default="handson")
p.add_argument("--thread", type=int)
p.add_argument("--parent", type=int, default=0)
p.add_argument("--agent", default="SNOWMART_COWORK_DB.SNOWMART.SNOWMART_AGENT")
p.add_argument("--role", help="この役割で実行する（例: SNOWMART_VIEWER）")
args = p.parse_args()

body = {"messages": [{"role": "user", "content": [{"type": "text", "text": args.question}]}]}
if args.thread:
    body.update(thread_id=args.thread, parent_message_id=args.parent)
body_sql = json.dumps(body, ensure_ascii=False).replace("$$", "")
sql = (f"SELECT SNOWFLAKE.CORTEX.DATA_AGENT_RUN('{args.agent}', $${body_sql}$$, TRUE) AS R")
t0 = time.time()
cmd = ["snow", "sql", "-c", args.connection, "-q", sql, "--format", "json"] + (["--role", args.role] if args.role else [])
out = subprocess.run(cmd,
                     capture_output=True, text=True)
elapsed = time.time() - t0
try:
    resp = json.loads(json.loads(out.stdout)[0]["R"])
except Exception:
    print(out.stdout[-3000:], out.stderr[-3000:])
    raise SystemExit(1)
for c in resp.get("content", []):
    if c.get("type") == "tool_use":
        tu = c["tool_use"]
        print(f"[tool] {tu['name']}: {json.dumps(tu.get('input', {}), ensure_ascii=False)[:200]}")
    elif c.get("type") == "text":
        print(c["text"])
for w in resp.get("warnings", []):
    print("[warning]", w)
meta = resp.get("metadata", {})
print(f"\n--- {elapsed:.0f}s thread_id={meta.get('thread_id')} message_id={meta.get('assistant_message_id') or meta.get('message_id')}")
print("metadata:", json.dumps(meta, ensure_ascii=False)[:400])
