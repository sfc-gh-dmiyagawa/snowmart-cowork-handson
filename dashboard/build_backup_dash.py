"""予備の「出店モニタリング」ダッシュボード（.dash）を作る。

ハンズオンでは Workspaces の CoCo（/dashboard）に dashboard/prompt.md の依頼文を渡して作るのが本筋。
CoCo がうまく作れなかったときに、この .dash を Workspaces にアップロードして続きを進める。
形式は Snowsight で作った .dash（version 2）に合わせている。Dashboards は Open Preview なので形式が変わる可能性がある。

実行: python3 dashboard/build_backup_dash.py  →  dashboard/出店モニタリング_予備.dash
検証: python3 dashboard/validate_dash.py dashboard/出店モニタリング_予備.dash
"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent
OUT = HERE / "出店モニタリング_予備.dash"
S = "SNOWMART_COWORK_DB.SNOWMART"
SITE_WHERE = "{{ filter('prefecture', 'PREFECTURE') }} AND {{ filter('min_score', 'TOTAL_SCORE') }}"
SITE_BINDINGS = [{"filter_id": "prefecture"}, {"filter_id": "min_score"}]
SALES_WHERE = "{{ filter('sales_period', 'SALES_DATE') }} AND {{ filter('prefecture', 's.PREFECTURE') }}"
SALES_BINDINGS = [{"filter_id": "sales_period"}, {"filter_id": "prefecture"}]

GREEN, YELLOW, DARK, RED = "#0E7C66", "#F2B33D", "#1B3A33", "#D9653B"


def cols(*pairs):
    return [{"name": n, "type": t} for n, t in pairs]


def num(field, precision=0):
    return {"field": field, "format": {"number": {"precision": precision, "thousands_sep": True}}}


def scorecard(tile_id, title, ds, column, decimals=0, suffix="", description=""):
    return {
        "tile_id": tile_id, "type": "chart", "title": title, "datasources": [ds],
        "spec": {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "data": {"name": "values"},
            "usermeta": {"snowflake": {"chartType": "scorecard", "scorecardConfig": {
                "currentColumn": column, "labelField": "", "format": "decimal", "decimals": decimals,
                "abbreviate": False, "comparisonEnabled": False, "sparklineEnabled": False,
                "labelEnabled": False, "suffix": suffix}}},
        },
        "description": description,
    }


DATASOURCES = {
    "ds-kpi-sites": {
        "type": "sql", "columns": cols(("SITES", "NUMBER"), ("ELIGIBLE", "NUMBER")),
        "sql": f"""SELECT COUNT(*) AS SITES, COUNT_IF(TOTAL_SCORE >= 80) AS ELIGIBLE
FROM {S}.CANDIDATE_SITES
WHERE {SITE_WHERE}""",
        "filter_bindings": SITE_BINDINGS,
    },
    "ds-kpi-avg-score": {
        "type": "sql", "columns": cols(("AVG_SCORE", "FLOAT")),
        "sql": f"""SELECT ROUND(AVG(TOTAL_SCORE), 1) AS AVG_SCORE
FROM {S}.CANDIDATE_SITES
WHERE {SITE_WHERE}""",
        "filter_bindings": SITE_BINDINGS,
    },
    "ds-kpi-rent-over": {
        "type": "sql", "columns": cols(("RENT_OVER", "NUMBER")),
        "sql": f"""SELECT COUNT_IF(MONTHLY_RENT_JPY / (EXPECTED_DAILY_SALES_JPY * 30) > 0.10) AS RENT_OVER
FROM {S}.CANDIDATE_SITES
WHERE {SITE_WHERE}""",
        "filter_bindings": SITE_BINDINGS,
    },
    "ds-score-ranking": {
        "type": "sql", "columns": cols(("SITE_LABEL", "VARCHAR"), ("TOTAL_SCORE", "NUMBER"), ("JUDGE", "VARCHAR")),
        "sql": f"""SELECT SITE_ID || ' ' || SITE_NAME AS SITE_LABEL,
       TOTAL_SCORE,
       CASE
           WHEN COMPETITORS_500M >= 5 OR NEAREST_OWN_STORE_M <= 300 THEN '回避条件に該当'
           WHEN MONTHLY_RENT_JPY / (EXPECTED_DAILY_SALES_JPY * 30) > 0.10 THEN '賃料比率10%超'
           WHEN TOTAL_SCORE >= 80 THEN '審査対象（80点以上）'
           ELSE '80点未満'
       END AS JUDGE
FROM {S}.CANDIDATE_SITES
WHERE {SITE_WHERE}
ORDER BY TOTAL_SCORE DESC""",
        "filter_bindings": SITE_BINDINGS,
    },
    "ds-score-vs-rent": {
        "type": "sql",
        "columns": cols(("SITE_LABEL", "VARCHAR"), ("TOTAL_SCORE", "NUMBER"), ("RENT_RATIO_PCT", "FLOAT"),
                        ("EXPECTED_DAILY_SALES_MAN", "FLOAT")),
        "sql": f"""SELECT SITE_ID || ' ' || SITE_NAME AS SITE_LABEL,
       TOTAL_SCORE,
       ROUND(MONTHLY_RENT_JPY / (EXPECTED_DAILY_SALES_JPY * 30) * 100, 1) AS RENT_RATIO_PCT,
       ROUND(EXPECTED_DAILY_SALES_JPY / 10000, 1) AS EXPECTED_DAILY_SALES_MAN
FROM {S}.CANDIDATE_SITES
WHERE {SITE_WHERE}""",
        "filter_bindings": SITE_BINDINGS,
    },
    "ds-site-table": {
        "type": "sql",
        "columns": cols(("SITE_ID", "VARCHAR"), ("SITE_NAME", "VARCHAR"), ("PREFECTURE", "VARCHAR"),
                        ("TOTAL_SCORE", "NUMBER"), ("RENT_RATIO_PCT", "FLOAT"), ("EXPECTED_DAILY_SALES_MAN", "FLOAT"),
                        ("COMPETITORS_500M", "NUMBER"), ("NEAREST_OWN_STORE_M", "NUMBER"), ("CLOSURES_3Y", "NUMBER"),
                        ("SURVEYOR", "VARCHAR"), ("STATUS", "VARCHAR")),
        "sql": f"""SELECT SITE_ID, SITE_NAME, PREFECTURE, TOTAL_SCORE,
       ROUND(MONTHLY_RENT_JPY / (EXPECTED_DAILY_SALES_JPY * 30) * 100, 1) AS RENT_RATIO_PCT,
       ROUND(EXPECTED_DAILY_SALES_JPY / 10000, 1) AS EXPECTED_DAILY_SALES_MAN,
       COMPETITORS_500M, NEAREST_OWN_STORE_M, CLOSURES_3Y, SURVEYOR, STATUS
FROM {S}.CANDIDATE_SITES
WHERE {SITE_WHERE}
ORDER BY TOTAL_SCORE DESC""",
        "filter_bindings": SITE_BINDINGS,
    },
    "ds-monthly-sales": {
        "type": "sql", "columns": cols(("MONTH", "DATE"), ("AVG_DAILY_SALES_MAN", "FLOAT")),
        "sql": f"""SELECT DATE_TRUNC('MONTH', d.SALES_DATE) AS MONTH,
       ROUND(AVG(d.SALES_AMOUNT) / 10000, 1) AS AVG_DAILY_SALES_MAN
FROM {S}.DAILY_SALES d
JOIN {S}.SNOWMART_STORES s ON s.STORE_ID = d.STORE_ID
WHERE {SALES_WHERE}
GROUP BY 1
ORDER BY 1""",
        "filter_bindings": SALES_BINDINGS,
    },
    "ds-sales-by-area-type": {
        "type": "sql", "columns": cols(("AREA_TYPE", "VARCHAR"), ("AVG_DAILY_SALES_MAN", "FLOAT")),
        "sql": f"""SELECT a.AREA_TYPE,
       ROUND(AVG(d.SALES_AMOUNT) / 10000, 1) AS AVG_DAILY_SALES_MAN
FROM {S}.DAILY_SALES d
JOIN {S}.SNOWMART_STORES s ON s.STORE_ID = d.STORE_ID
JOIN {S}.AREA_MASTER a ON a.PREFECTURE = s.PREFECTURE AND a.CITY = s.CITY
WHERE {SALES_WHERE}
GROUP BY 1
ORDER BY 2 DESC""",
        "filter_bindings": SALES_BINDINGS,
    },
    "ds-review-category": {
        "type": "sql", "columns": cols(("CATEGORY", "VARCHAR"), ("SENTIMENT", "VARCHAR"), ("REVIEWS", "NUMBER")),
        "sql": f"""SELECT r.CATEGORY, r.SENTIMENT, COUNT(*) AS REVIEWS
FROM {S}.REVIEW_INSIGHTS r
JOIN {S}.SNOWMART_STORES s ON s.STORE_ID = r.STORE_ID
WHERE {{{{ filter('prefecture', 's.PREFECTURE') }}}}
GROUP BY 1, 2""",
        "filter_bindings": [{"filter_id": "prefecture"}],
    },
    "ds-prefecture-options": {
        "type": "sql",
        "sql": f"""SELECT DISTINCT PREFECTURE FROM {S}.SNOWMART_STORES
UNION SELECT DISTINCT PREFECTURE FROM {S}.CANDIDATE_SITES
ORDER BY 1""",
    },
}

FILTERS = {
    "prefecture": {"label": "都道府県", "mode": "multi_select", "valueType": "STRING",
                   "options": {"source": "query", "datasources": ["ds-prefecture-options"]}, "default_values": []},
    "min_score": {"label": "評価点", "mode": "range", "valueType": "NUMBER", "default_values": []},
    "sales_period": {"label": "売上の期間", "mode": "range", "valueType": "DATE", "default_values": []},
}

TAB_SITES = [
    {"tile_id": "guide-sites", "type": "text", "title": "",
     "text": "**候補物件** — 評価点は数値だけの指標。災害リスクと審査委員会の決定は社内文書にあるので、"
             "気になる候補は CoWork でこのタイルに質問する（例：「この中で浸水リスクがある候補は？」）。"},
    scorecard("kpi-sites", "候補物件数", "ds-kpi-sites", "SITES", suffix="件"),
    scorecard("kpi-eligible", "審査対象（80点以上）", "ds-kpi-sites", "ELIGIBLE", suffix="件"),
    scorecard("kpi-avg-score", "平均評価点", "ds-kpi-avg-score", "AVG_SCORE", decimals=1, suffix="点"),
    scorecard("kpi-rent-over", "賃料比率10%超", "ds-kpi-rent-over", "RENT_OVER", suffix="件",
              description="2026年12月審査からの新基準（議事録 決定1）"),
    {"tile_id": "score-ranking", "type": "chart", "title": "候補物件の評価点（色は判定）",
     "datasources": ["ds-score-ranking"],
     "spec": {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", "data": {"name": "values"},
              "mark": {"type": "bar", "cornerRadiusEnd": 2},
              "encoding": {
                  "y": {"field": "SITE_LABEL", "type": "nominal", "title": None,
                        "sort": {"field": "TOTAL_SCORE", "order": "descending"}},
                  "x": {"field": "TOTAL_SCORE", "type": "quantitative", "title": "評価点", "scale": {"domain": [0, 100]}},
                  "color": {"field": "JUDGE", "type": "nominal", "title": "判定",
                            "scale": {"domain": ["審査対象（80点以上）", "賃料比率10%超", "回避条件に該当", "80点未満"],
                                      "range": [GREEN, YELLOW, RED, "#B7C9C2"]}},
                  "tooltip": [{"field": "SITE_LABEL", "title": "候補"}, {"field": "TOTAL_SCORE", "title": "評価点"},
                              {"field": "JUDGE", "title": "判定"}]}}},
    {"tile_id": "score-vs-rent", "type": "chart", "title": "評価点 × 賃料比率（円の大きさ＝想定日販）",
     "datasources": ["ds-score-vs-rent"],
     "spec": {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", "data": {"name": "values"},
              "layer": [
                  {"mark": {"type": "rule", "strokeDash": [4, 4], "color": RED},
                   "encoding": {"y": {"datum": 10}}},
                  {"mark": {"type": "circle", "opacity": 0.8, "color": GREEN},
                   "encoding": {
                       "x": {"field": "TOTAL_SCORE", "type": "quantitative", "title": "評価点", "scale": {"zero": False}},
                       "y": {"field": "RENT_RATIO_PCT", "type": "quantitative", "title": "賃料比率（%）"},
                       "size": {"field": "EXPECTED_DAILY_SALES_MAN", "type": "quantitative", "title": "想定日販（万円）"},
                       "tooltip": [{"field": "SITE_LABEL", "title": "候補"}, {"field": "TOTAL_SCORE", "title": "評価点"},
                                   {"field": "RENT_RATIO_PCT", "title": "賃料比率（%）"},
                                   {"field": "EXPECTED_DAILY_SALES_MAN", "title": "想定日販（万円）"}]}}]}},
    {"tile_id": "site-table", "type": "table", "title": "候補物件の一覧（評価点の高い順）",
     "datasources": ["ds-site-table"],
     "spec": {"columns": [{"field": "SITE_ID"}, {"field": "SITE_NAME"}, {"field": "PREFECTURE"},
                          num("TOTAL_SCORE"), num("RENT_RATIO_PCT", 1), num("EXPECTED_DAILY_SALES_MAN", 1),
                          num("COMPETITORS_500M"), num("NEAREST_OWN_STORE_M"), num("CLOSURES_3Y"),
                          {"field": "SURVEYOR"}, {"field": "STATUS"}]}},
]

TAB_STORES = [
    {"tile_id": "guide-stores", "type": "text", "title": "",
     "text": "**既存店とレビュー** — 出店先の立地タイプで、既存店の日販がどれくらいになるかの目安。"
             "レビューは Part 1 で AI 関数が分類した結果（REVIEW_INSIGHTS）。"},
    {"tile_id": "monthly-sales", "type": "chart", "title": "既存店の平均日販の推移（万円）",
     "datasources": ["ds-monthly-sales"],
     "spec": {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", "data": {"name": "values"},
              "mark": {"type": "line", "point": True, "color": GREEN},
              "encoding": {"x": {"field": "MONTH", "type": "temporal", "title": "月", "timeUnit": "yearmonth"},
                           "y": {"field": "AVG_DAILY_SALES_MAN", "type": "quantitative", "title": "平均日販（万円）",
                                 "scale": {"zero": False}},
                           "tooltip": [{"field": "MONTH", "type": "temporal", "timeUnit": "yearmonth", "title": "月"},
                                       {"field": "AVG_DAILY_SALES_MAN", "title": "平均日販（万円）"}]}}},
    {"tile_id": "sales-by-area-type", "type": "chart", "title": "立地タイプ別の平均日販（万円）",
     "datasources": ["ds-sales-by-area-type"],
     "spec": {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", "data": {"name": "values"},
              "mark": {"type": "bar", "color": DARK},
              "encoding": {"x": {"field": "AREA_TYPE", "type": "nominal", "title": "立地タイプ",
                                 "sort": {"field": "AVG_DAILY_SALES_MAN", "order": "descending"}},
                           "y": {"field": "AVG_DAILY_SALES_MAN", "type": "quantitative", "title": "平均日販（万円）"}}}},
    {"tile_id": "review-category", "type": "chart", "title": "レビューのカテゴリ別件数（色は感情）",
     "datasources": ["ds-review-category"],
     "spec": {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", "data": {"name": "values"},
              "mark": "bar",
              "encoding": {"y": {"field": "CATEGORY", "type": "nominal", "title": None,
                                 "sort": {"op": "sum", "field": "REVIEWS", "order": "descending"}},
                           "x": {"field": "REVIEWS", "type": "quantitative", "title": "件数", "stack": "zero"},
                           "color": {"field": "SENTIMENT", "type": "nominal", "title": "感情",
                                     "scale": {"domain": ["positive", "neutral", "mixed", "negative"],
                                               "range": [GREEN, "#B7C9C2", YELLOW, RED]}}}}},
]

LAYOUT = {
    "sites": {"meta": {"default": True}, "positions": {
        "guide-sites": {"x": 0, "y": 0, "w": 12, "h": 1},
        "kpi-sites": {"x": 0, "y": 1, "w": 3, "h": 2},
        "kpi-eligible": {"x": 3, "y": 1, "w": 3, "h": 2},
        "kpi-avg-score": {"x": 6, "y": 1, "w": 3, "h": 2},
        "kpi-rent-over": {"x": 9, "y": 1, "w": 3, "h": 2},
        "score-ranking": {"x": 0, "y": 3, "w": 6, "h": 6},
        "score-vs-rent": {"x": 6, "y": 3, "w": 6, "h": 6},
        "site-table": {"x": 0, "y": 9, "w": 12, "h": 5},
    }},
    "stores": {"positions": {
        "guide-stores": {"x": 0, "y": 0, "w": 12, "h": 1},
        "monthly-sales": {"x": 0, "y": 1, "w": 12, "h": 4},
        "sales-by-area-type": {"x": 0, "y": 5, "w": 6, "h": 4},
        "review-category": {"x": 6, "y": 5, "w": 6, "h": 4},
    }},
}

DASH = {
    "version": 2,
    "title": "出店モニタリング（スノーマート・架空）",
    "filters": FILTERS,
    "datasources": DATASOURCES,
    "layout": LAYOUT,
    "tabs": [{"tab_id": "sites", "title": "候補物件", "tiles": TAB_SITES},
             {"tab_id": "stores", "title": "既存店とレビュー", "tiles": TAB_STORES}],
    "spec_version": 2,
}

if __name__ == "__main__":
    OUT.write_text(json.dumps(DASH, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)
