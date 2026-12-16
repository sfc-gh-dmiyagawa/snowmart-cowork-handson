"""予備ダッシュボード（.dash）の全データソースを、閲覧ロール SNOWMART_VIEWER（セカンダリロールなし）で実行して確かめる。

フィルターのプレースホルダは2通りに置き換える。
  all   : すべて TRUE（フィルター未選択）
  narrow: 都道府県・評価点・期間を具体的な条件にした状態
実行: python3 dashboard/validate_dash.py dashboard/出店モニタリング_予備.dash [-c 接続名]
"""
import argparse
import json
import pathlib
import re
import subprocess
import tempfile

ROLE = "SNOWMART_VIEWER"
NARROW = {
    "prefecture": lambda col: f"{col or 'PREFECTURE'} IN ('新潟県', '京都府', '東京都')",
    "min_score": lambda col: f"{col or 'TOTAL_SCORE'} BETWEEN 80 AND 100",
    "sales_period": lambda col: f"{col or 'SALES_DATE'} BETWEEN '2025-01-01' AND '2025-12-31'",
}


def substitute(sql, mode):
    def repl(m):
        name, col = m.group(1), m.group(2)
        return NARROW[name](col) if mode == "narrow" and name in NARROW else "TRUE"

    sql = re.sub(r"\{\{\s*filter\('(\w+)'(?:,\s*'([\w.]+)')?\)\s*\}\}", repl, sql)
    assert "{{" not in sql, sql
    return sql


def run(conn, sql):
    script = f"USE ROLE {ROLE};\nUSE SECONDARY ROLES NONE;\nUSE WAREHOUSE SNOWMART_WH;\n{sql};\n"
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8") as f:
        f.write(script)
    res = subprocess.run(["snow", "sql", "-c", conn, "--format", "JSON", "-f", f.name], capture_output=True, text=True)
    if res.returncode != 0:
        return None, res.stdout[-600:] + res.stderr[-600:]
    return json.loads(res.stdout)[-1], None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("-c", "--connection", default="handson")
    args = ap.parse_args()
    dash = json.loads(pathlib.Path(args.path).read_text(encoding="utf-8"))
    failed = 0
    for name, ds in dash["datasources"].items():
        for mode in ("all", "narrow"):
            rows, err = run(args.connection, substitute(ds["sql"], mode))
            if err:
                failed += 1
                print(f"NG  {name} [{mode}]\n{err}")
                continue
            expected = [c["name"] for c in ds.get("columns", [])]
            missing = [c for c in expected if rows and c not in rows[0]]
            failed += bool(missing)
            first = json.dumps(rows[0], ensure_ascii=False)[:120] if rows else "(0 rows)"
            print(f"{'NG ' if missing else 'OK '} {name} [{mode}] {len(rows)} rows {first}")
    print("FAILED" if failed else "ALL OK", failed)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
