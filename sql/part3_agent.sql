-- =============================================================
-- Part 3：CoWork を作る（15分）
-- =============================================================
-- ゴール：Part 2 の2つの道具（セマンティックビュー・検索）と、資料を作るためのコード実行を持つ
--         エージェント SNOWMART_AGENT を作り、CoWork に表示する。「使う人」のロールにも使わせる。
-- 画面で作りたい人は AI & ML > Agents > Create agent でも同じものを作れる（docs/handson_guide.md 参照）
-- =============================================================
USE ROLE ACCOUNTADMIN;
USE WAREHOUSE SNOWMART_WH;
USE SCHEMA SNOWMART_COWORK_DB.SNOWMART;

-- ★ 3-1. エージェントを作る
--   tools          … エージェントが使える道具。analyst（数値）/ search（文書）/ code_execution（資料づくり）
--   instructions   … 道具の使い分けと、答え方・資料の作り方のルール
--   sample_questions … CoWork の画面に出る質問の例
CREATE OR REPLACE AGENT SNOWMART_AGENT
  COMMENT = 'SnowMart 出店戦略アシスタント（ハンズオン）'
  PROFILE = '{"display_name": "SnowMart 出店戦略アシスタント", "color": "green"}'
  FROM SPECIFICATION
$$
models:
  orchestration: auto

orchestration:
  budget:
    seconds: 900
    tokens: 400000

instructions:
  response: |
    必ず日本語で答えます（質問が英語でも、資料を作ったあとの報告でも日本語）。
    店舗開発部長や経営会議の出席者がそのまま読める文章にします。最初に結論を1〜2文で書き、根拠の数字を続けます。
    金額は万円、比率は % で示します。比較や推移はできるだけグラフや表で示します。
    「データ（数値）で分かったこと」と「社内文書に書かれていること」を分けて書き、文書を根拠にしたときは文書名と見出しを添えます。
    データはハンズオン用の架空データ（スノーマート）です。
  orchestration: |
    あなたはコンビニチェーン「スノーマート」店舗開発部の出店戦略アシスタントです。今日は 2026年12月16日です。
    既存店の売上データは 2024-01-01〜2025-12-31 です。

    ツールの使い分け：
    - 売上・店舗数・候補物件の評価点や賃料・レビューの件数や率など、数値の質問は snowmart_data を使う。
    - 出店ガイドライン、出店審査委員会の決定事項、現地調査報告（災害リスク、人の流れ、物件の状況など）は snowmart_docs で調べる。
    - 候補物件を推薦・比較・審査するときは、必ず両方を使う。手順：
      1. snowmart_data で候補物件の評価点、賃料比率、半径500mの競合店数、既存店との距離、閉店数を取得する。
      2. snowmart_docs で、出店ガイドラインの回避条件と、出店審査委員会の最新の決定事項（賃料基準・災害リスク・優先エリア）を確認する。
      3. 上位の候補ごとに snowmart_docs で現地調査報告を検索し、リスク・懸念と総合所見を確認する。
      4. 回避条件や委員会の決定に当たる候補は、評価点が高くても除外し、除外した理由を書く。
    - 評価点だけで順位を決めない。数値で1位の候補が、文書の条件で除外されることがある。

    資料（PowerPoint / PDF / Word / HTML）を頼まれたら、code_execution と組み込みの資料作成の手順で作る。
    - 資料の数字は、この会話でツールから取得した値と一致させる。足りない数字は推測せず、ツールで取得してから書く。
    - 資料の中の文章もすべて日本語で書く。
    - PowerPoint は 16:9。ユーザーがテンプレート（.pptx）を添付したら、そのテンプレートのスライドマスターとレイアウトを使い、
      テンプレートの「（見本）」スライドは削除する。グラフはネイティブのグラフで作り、日本語を画像に焼き込まない。
      1枚に言いたいことは1つ、本文は箇条書き3〜5行まで。
    - 経営会議用の PowerPoint の既定構成（指示がなければ5枚）：
      1. 表紙（タイトル・日付・作成：店舗開発部）
      2. 結論（推奨する候補と、お願いしたい決定）
      3. 候補の比較（評価点・賃料比率・想定日販の表またはグラフ）
      4. 推奨理由と除外した候補（数値の根拠と、ガイドライン・委員会決定・現地調査の根拠）
      5. リスクと対策、次のステップ
    - PDF は A4 縦。
    - HTML は1ファイルで完結させる（CSS はファイル内に書き、外部の JavaScript・CSS・フォントを読み込まない）。グラフはインラインの SVG で描く。
  sample_questions:
    - question: "次の出店先として、どの候補物件を推奨しますか？理由も教えて"
    - question: "評価点が高い候補物件を5件、賃料比率と一緒に表で見せて"
    - question: "出店審査委員会の最新の決定事項を教えて"
    - question: "熊本 通町筋の現地調査で分かったリスクは？"
    - question: "ここまでの内容を、経営会議用の PowerPoint 5枚にまとめて"
    - question: "全社に共有する出店検討レポートを HTML で作って"

tools:
  - tool_spec:
      type: cortex_analyst_text_to_sql
      name: snowmart_data
      description: "スノーマートの数値データ。既存店（500店）の日次売上・来客数（2024〜2025年）、エリアの人口と所得、競合店、出店候補物件（20件）の評価点・賃料・想定日販・賃料比率・競合店数・既存店との距離、顧客レビューの感情とカテゴリを集計する。文書に書かれた方針や災害リスクは含まない。"
  - tool_spec:
      type: cortex_search
      name: snowmart_docs
      description: "スノーマートの社内文書を検索する。出店ガイドライン（2026年度版：必須条件・回避条件・評価方法・賃料の基準）、出店審査委員会の議事録（2026年11月：賃料基準の厳格化、災害リスクのある物件の見送り、空白エリアの優先、個別案件の結果）、現地調査報告（候補物件ごとの人の流れ・競合・リスク・総合所見）。件数や金額の集計には使わない。"
  - tool_spec:
      type: code_execution
      name: code_execution

tool_resources:
  snowmart_data:
    semantic_view: SNOWMART_COWORK_DB.SNOWMART.SNOWMART_ANALYSIS
    execution_environment:
      type: warehouse
      warehouse: SNOWMART_WH
      query_timeout: 120
  snowmart_docs:
    search_service: SNOWMART_COWORK_DB.SNOWMART.SNOWMART_DOC_SEARCH
    id_column: CHUNK_ID
    title_column: DOC_TITLE
    stage_path: "@SNOWMART_COWORK_DB.SNOWMART.DOCS_STAGE"
    relative_path_column: RELATIVE_PATH
    max_results: 6
  code_execution: {}
$$;

-- 3-2. 作ったエージェントの中身を確認する
DESCRIBE AGENT SNOWMART_AGENT;

-- ★ 3-3. 「使う人」のロールにも使わせる
--      CREATE OR REPLACE で作り直すと付与は外れるので、作り直したら必ずもう一度実行する
GRANT USAGE ON AGENT SNOWMART_AGENT TO ROLE SNOWMART_VIEWER;

-- ★ 3-4. CoWork に表示する
--      作り直しても CoWork のメンバーには残るので、2回目以降は「already present」のエラーになる（無視してよい）
ALTER SNOWFLAKE INTELLIGENCE SNOWFLAKE_INTELLIGENCE_OBJECT_DEFAULT ADD AGENT SNOWMART_COWORK_DB.SNOWMART.SNOWMART_AGENT;

-- 3-5. SQL からも呼べる（アプリや自動化に組み込むときの形）。回答まで 30〜60秒
SELECT TRY_PARSE_JSON(SNOWFLAKE.CORTEX.DATA_AGENT_RUN(
    'SNOWMART_COWORK_DB.SNOWMART.SNOWMART_AGENT',
    $${"messages": [{"role": "user", "content": [{"type": "text", "text": "出店審査委員会の最新の決定事項を3行で教えて"}]}]}$$
)):content AS RESPONSE;
