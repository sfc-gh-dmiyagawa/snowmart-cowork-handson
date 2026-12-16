-- =============================================================
-- Part 2：CoWork の材料を作る（20分）
-- =============================================================
-- ゴール：エージェントが使う2つの道具を用意する
--   (A) 社内文書（PDF 6本）を読める検索サービス SNOWMART_DOC_SEARCH
--   (B) 売上・店舗・候補物件・レビューの意味を定義したセマンティックビュー SNOWMART_ANALYSIS
-- 【使う人】(A) の 2-1・2-4、(B) の 2-7 だけ実行し、結果を眺めるだけでもよい
-- =============================================================
USE ROLE ACCOUNTADMIN;
USE WAREHOUSE SNOWMART_WH;
USE SCHEMA SNOWMART_COWORK_DB.SNOWMART;

-- -------------------------------------------------------------
-- (A) PDF → 検索サービス
-- -------------------------------------------------------------
-- ★ 2-1. ステージにある PDF の一覧
SELECT RELATIVE_PATH, SIZE, LAST_MODIFIED FROM DIRECTORY(@DOCS_STAGE) ORDER BY RELATIVE_PATH;

-- 2-2. AI_PARSE_DOCUMENT で PDF を Markdown に変換する（6本で約30秒）
--      LAYOUT モードは見出しと表の構造を残すので、後で見出し単位に分けられる。
--      各ページの上にある社名のヘッダーは検索の邪魔なので取り除く
CREATE OR REPLACE TABLE DOC_PAGES
  COMMENT = 'PDF を AI_PARSE_DOCUMENT（LAYOUT）で読み取った結果'
AS
WITH parsed AS (
    SELECT
        RELATIVE_PATH,
        CASE
            WHEN RELATIVE_PATH ILIKE 'guideline%' THEN '出店ガイドライン'
            WHEN RELATIVE_PATH ILIKE 'committee%' THEN '出店審査委員会 議事録'
            ELSE '現地調査報告'
        END AS DOC_TYPE,
        REGEXP_REPLACE(
            AI_PARSE_DOCUMENT(TO_FILE('@DOCS_STAGE', RELATIVE_PATH), {'mode': 'LAYOUT'}):content::VARCHAR,
            '(SnowMart\\s*)?スノーマート株式会社\\s*社外秘（ハンズオン用の架空データ）', '') AS CONTENT
    FROM DIRECTORY(@DOCS_STAGE)
    WHERE RELATIVE_PATH ILIKE '%.pdf'
)
SELECT RELATIVE_PATH, DOC_TYPE,
       REGEXP_SUBSTR(CONTENT, '^# (.+)$', 1, 1, 'm', 1) AS DOC_TITLE,  -- 最初の見出し＝文書名
       CONTENT
FROM parsed;

SELECT RELATIVE_PATH, DOC_TYPE, DOC_TITLE, LENGTH(CONTENT) AS CHARS FROM DOC_PAGES;

-- 2-3. 見出し（# / ## / ###）ごとに分け、文書名と見出しを本文の先頭に付ける
--      「リスク・懸念」がどの候補の話か分かるようにするため。
--      ARRAY_CONSTRUCT_COMPACT は NULL を飛ばす（CONCAT_WS は NULL が1つでもあると全体が NULL になる）
CREATE OR REPLACE TABLE DOC_CHUNKS
  COMMENT = '検索用に見出し単位で分けた社内文書'
AS
SELECT
    p.RELATIVE_PATH || '#' || LPAD(c.INDEX, 3, '0') AS CHUNK_ID,
    p.RELATIVE_PATH,
    p.DOC_TYPE,
    p.DOC_TITLE,
    ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
        NULLIF(c.VALUE:headers:h1::VARCHAR, p.DOC_TITLE), c.VALUE:headers:h2::VARCHAR, c.VALUE:headers:h3::VARCHAR), ' / ') AS SECTION,
    c.VALUE:chunk::VARCHAR AS CHUNK,
    ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
        '【' || p.DOC_TITLE || '】',
        NULLIF(c.VALUE:headers:h1::VARCHAR, p.DOC_TITLE),
        c.VALUE:headers:h2::VARCHAR,
        c.VALUE:headers:h3::VARCHAR,
        c.VALUE:chunk::VARCHAR), '\n') AS SEARCH_TEXT
FROM DOC_PAGES p,
     LATERAL FLATTEN(SNOWFLAKE.CORTEX.SPLIT_TEXT_MARKDOWN_HEADER(
         p.CONTENT, OBJECT_CONSTRUCT('#', 'h1', '##', 'h2', '###', 'h3'), 1500, 100)) c;

SELECT DOC_TYPE, COUNT(*) AS CHUNKS FROM DOC_CHUNKS GROUP BY DOC_TYPE;
SELECT CHUNK_ID, SECTION, LEFT(CHUNK, 80) AS PREVIEW FROM DOC_CHUNKS WHERE SECTION ILIKE '%熊本%';

-- ★ 2-4. 検索サービスを作る（作成に1〜2分）。日本語に強い多言語の埋め込みモデルを使う
CREATE OR REPLACE CORTEX SEARCH SERVICE SNOWMART_DOC_SEARCH
  ON SEARCH_TEXT
  ATTRIBUTES DOC_TYPE, DOC_TITLE
  WAREHOUSE = SNOWMART_WH
  TARGET_LAG = '1 day'
  EMBEDDING_MODEL = 'snowflake-arctic-embed-l-v2.0'
  COMMENT = '出店ガイドライン・審査委員会議事録・現地調査報告の検索'
AS
SELECT CHUNK_ID, RELATIVE_PATH, DOC_TYPE, DOC_TITLE, SECTION, SEARCH_TEXT
FROM DOC_CHUNKS;

-- 2-5. 自然言語で検索してみる。表データには無い「災害リスク」が文書から見つかる
SELECT PARSE_JSON(SNOWFLAKE.CORTEX.SEARCH_PREVIEW(
    'SNOWMART_COWORK_DB.SNOWMART.SNOWMART_DOC_SEARCH',
    '{"query": "熊本の候補物件に災害のリスクはありますか", "columns": ["DOC_TITLE", "SECTION", "SEARCH_TEXT"], "limit": 3}'
)):results AS RESULTS;

SELECT PARSE_JSON(SNOWFLAKE.CORTEX.SEARCH_PREVIEW(
    'SNOWMART_COWORK_DB.SNOWMART.SNOWMART_DOC_SEARCH',
    '{"query": "賃料の基準は最近変わりましたか", "columns": ["DOC_TITLE", "SECTION", "SEARCH_TEXT"], "limit": 3}'
)):results AS RESULTS;

-- -------------------------------------------------------------
-- (B) セマンティックビュー
-- -------------------------------------------------------------
-- 2-6. テーブルの「意味」（何が日販で、どれが候補物件か）を一度だけ定義する
--      SQL が苦手な人は、Snowsight の CoCo に docs/handson_guide.md の依頼文を貼って作ってもよい（名前は SNOWMART_ANALYSIS にそろえる）
CREATE OR REPLACE SEMANTIC VIEW SNOWMART_ANALYSIS
  TABLES (
    stores     AS SNOWMART_STORES   PRIMARY KEY (STORE_ID) WITH SYNONYMS = ('店舗', '既存店') COMMENT = 'スノーマートの既存店舗（500店）',
    sales      AS DAILY_SALES       PRIMARY KEY (STORE_ID, SALES_DATE) WITH SYNONYMS = ('売上', '日次売上') COMMENT = '既存店の日次売上（2024-01-01〜2025-12-31）',
    area       AS AREA_MASTER       PRIMARY KEY (AREA_ID) UNIQUE (PREFECTURE, CITY) WITH SYNONYMS = ('エリア', '市区町村') COMMENT = 'エリア（市区町村）マスタ',
    competitor AS COMPETITOR_STORES PRIMARY KEY (COMPETITOR_ID) WITH SYNONYMS = ('競合', '競合店') COMMENT = '競合コンビニの店舗',
    sites      AS CANDIDATE_SITES   PRIMARY KEY (SITE_ID) WITH SYNONYMS = ('候補物件', '出店候補', '候補地') COMMENT = '出店候補物件（20件）。評価点は100点満点で80点以上が審査対象。災害リスクや審査委員会の決定はこの表には無く、社内文書にある',
    reviews    AS REVIEW_INSIGHTS   PRIMARY KEY (REVIEW_ID) WITH SYNONYMS = ('レビュー', '口コミ', '顧客の声') COMMENT = '顧客レビューと AI で判定した感情・カテゴリ'
  )
  RELATIONSHIPS (
    sales_to_store     AS sales (STORE_ID) REFERENCES stores,
    review_to_store    AS reviews (STORE_ID) REFERENCES stores,
    store_to_area      AS stores (PREFECTURE, CITY) REFERENCES area (PREFECTURE, CITY),
    competitor_to_area AS competitor (PREFECTURE, CITY) REFERENCES area (PREFECTURE, CITY),
    site_to_area       AS sites (PREFECTURE, CITY) REFERENCES area (PREFECTURE, CITY)
  )
  FACTS (
    sales.sales_amount   AS SALES_AMOUNT   COMMENT = '日販（円）。集計は METRICS の avg_daily_sales / total_sales を使う',
    sales.customer_count AS CUSTOMER_COUNT COMMENT = '来客数'
  )
  DIMENSIONS (
    stores.store_id          AS STORE_ID          COMMENT = '店舗ID',
    stores.store_name        AS STORE_NAME        WITH SYNONYMS = ('店舗名', '店名'),
    stores.store_prefecture  AS PREFECTURE        WITH SYNONYMS = ('都道府県', '県'),
    stores.store_city        AS CITY              WITH SYNONYMS = ('市区町村', '市', '区'),
    stores.store_type        AS STORE_TYPE        WITH SYNONYMS = ('直営・FC'),
    stores.open_date         AS OPEN_DATE         WITH SYNONYMS = ('開店日'),
    area.area_type           AS AREA_TYPE         WITH SYNONYMS = ('立地タイプ', 'エリア種別') COMMENT = 'オフィス街 / 商業地 / 駅前繁華街 / 住宅地 / 郊外',
    area.population          AS POPULATION        WITH SYNONYMS = ('人口'),
    area.avg_annual_income   AS AVG_ANNUAL_INCOME WITH SYNONYMS = ('平均年収', '所得'),
    area.daytime_ratio       AS DAYTIME_POPULATION_RATIO WITH SYNONYMS = ('昼間人口比率'),
    sales.sales_date         AS SALES_DATE        WITH SYNONYMS = ('日付', '売上日'),
    sales.sales_month        AS DATE_TRUNC('MONTH', SALES_DATE) WITH SYNONYMS = ('月', '年月'),
    competitor.chain_name    AS CHAIN_NAME        WITH SYNONYMS = ('競合チェーン', 'チェーン名'),
    sites.site_id            AS SITE_ID           WITH SYNONYMS = ('候補ID') COMMENT = 'C01〜C20',
    sites.site_name          AS SITE_NAME         WITH SYNONYMS = ('候補物件名', '物件名'),
    sites.site_prefecture    AS PREFECTURE        COMMENT = '候補物件の都道府県',
    sites.site_city          AS CITY              COMMENT = '候補物件の市区町村',
    sites.nearest_station    AS NEAREST_STATION   WITH SYNONYMS = ('最寄り駅'),
    sites.access_type        AS ACCESS_TYPE       COMMENT = '駅近 / 幹線道路沿い',
    sites.nearest_own_store  AS NEAREST_OWN_STORE_ID COMMENT = '最寄りの既存店ID',
    sites.status             AS STATUS            WITH SYNONYMS = ('審査状況'),
    sites.surveyor           AS SURVEYOR          WITH SYNONYMS = ('調査担当'),
    sites.survey_date        AS SURVEY_DATE       WITH SYNONYMS = ('調査日'),
    reviews.sentiment        AS SENTIMENT         WITH SYNONYMS = ('感情') COMMENT = 'positive / negative / neutral / mixed',
    reviews.category         AS CATEGORY          WITH SYNONYMS = ('不満のカテゴリ', 'レビューの分類'),
    reviews.review_date      AS REVIEW_DATE,
    reviews.age_group        AS REVIEWER_AGE_GROUP WITH SYNONYMS = ('年代'),
    sites.monthly_rent          AS MONTHLY_RENT_JPY          WITH SYNONYMS = ('賃料', '家賃') COMMENT = '月額賃料（円）',
    sites.expected_daily_sales  AS EXPECTED_DAILY_SALES_JPY  WITH SYNONYMS = ('想定日販') COMMENT = '想定日販（円）',
    sites.rent_ratio_pct        AS ROUND(MONTHLY_RENT_JPY / (EXPECTED_DAILY_SALES_JPY * 30) * 100, 1)
                                WITH SYNONYMS = ('賃料比率') COMMENT = '賃料比率（%）＝月額賃料 ÷ 想定月商（想定日販×30日）× 100',
    sites.total_score           AS TOTAL_SCORE               WITH SYNONYMS = ('評価点', 'スコア') COMMENT = '評価点の合計（100点満点）',
    sites.score_population      AS SCORE_POPULATION          COMMENT = '評価点：商圏人口・昼間人口（20点満点）',
    sites.score_competition     AS SCORE_COMPETITION         COMMENT = '評価点：競合密度（20点満点）',
    sites.score_distance        AS SCORE_DISTANCE            COMMENT = '評価点：既存店との距離（20点満点）',
    sites.score_income          AS SCORE_INCOME              COMMENT = '評価点：所得水準（20点満点）',
    sites.score_access          AS SCORE_ACCESS              COMMENT = '評価点：立地アクセス（20点満点）',
    sites.trade_area_population AS TRADE_AREA_POPULATION     WITH SYNONYMS = ('商圏人口') COMMENT = '半径500mの居住人口',
    sites.daytime_population    AS DAYTIME_POPULATION        WITH SYNONYMS = ('昼間人口') COMMENT = '半径500mの昼間人口',
    sites.competitors_500m      AS COMPETITORS_500M          WITH SYNONYMS = ('競合店数') COMMENT = '半径500mの競合店数（5店以上は回避条件）',
    sites.nearest_own_store_m   AS NEAREST_OWN_STORE_M       WITH SYNONYMS = ('既存店との距離') COMMENT = '最寄りの既存店までの距離（m）。300m以内は回避条件。NULL は近くに既存店なし',
    sites.closures_3y           AS CLOSURES_3Y               COMMENT = '過去3年のコンビニ閉店数（2件以上は要注意）',
    sites.walk_minutes          AS WALK_MINUTES              COMMENT = '最寄り駅から徒歩（分）',
    sites.site_floor_area       AS FLOOR_AREA_SQM            COMMENT = '面積（平方メートル）',
    reviews.rating              AS RATING                    COMMENT = '星評価（1〜5）'
  )
  METRICS (
    stores.store_count          AS COUNT(DISTINCT stores.STORE_ID) WITH SYNONYMS = ('店舗数'),
    sales.avg_daily_sales       AS AVG(sales.SALES_AMOUNT)         WITH SYNONYMS = ('平均日販', '日販') COMMENT = '1店1日あたりの売上（円）',
    sales.total_sales           AS SUM(sales.SALES_AMOUNT)         WITH SYNONYMS = ('売上合計', '総売上'),
    sales.total_customers       AS SUM(sales.CUSTOMER_COUNT)       WITH SYNONYMS = ('来客数'),
    sales.avg_unit_price        AS AVG(sales.AVG_UNIT_PRICE)       WITH SYNONYMS = ('客単価'),
    competitor.competitor_count AS COUNT(competitor.COMPETITOR_ID) WITH SYNONYMS = ('競合の店舗数'),
    sites.site_count            AS COUNT(sites.SITE_ID)            WITH SYNONYMS = ('候補数'),
    sites.avg_total_score       AS AVG(sites.TOTAL_SCORE)          WITH SYNONYMS = ('平均評価点'),
    reviews.review_count        AS COUNT(reviews.REVIEW_ID)        WITH SYNONYMS = ('レビュー件数'),
    reviews.negative_ratio      AS AVG(IFF(reviews.SENTIMENT = 'negative', 1, 0)) WITH SYNONYMS = ('ネガティブ率') COMMENT = '0〜1。高いほど不満が多い',
    reviews.avg_rating          AS AVG(reviews.RATING)             WITH SYNONYMS = ('平均評価', '星の平均')
  )
  COMMENT = 'スノーマート 店舗・売上・エリア・競合・出店候補・レビューの分析モデル（CoWork 用）';

-- ★ 2-7. セマンティックビューに直接問い合わせる（CoWork はこれを裏で使う）
SELECT * FROM SEMANTIC_VIEW(
    SNOWMART_ANALYSIS
    DIMENSIONS sites.site_id, sites.site_name, sites.status,
               sites.total_score, sites.rent_ratio_pct, sites.competitors_500m, sites.nearest_own_store_m
)
ORDER BY total_score DESC
LIMIT 10;

SELECT * FROM SEMANTIC_VIEW(
    SNOWMART_ANALYSIS
    DIMENSIONS stores.store_prefecture
    METRICS sales.avg_daily_sales, stores.store_count
)
ORDER BY avg_daily_sales DESC
LIMIT 10;

-- 2-8. 「使う人」のロールにも使わせる
GRANT USAGE ON CORTEX SEARCH SERVICE SNOWMART_DOC_SEARCH TO ROLE SNOWMART_VIEWER;
GRANT SELECT, REFERENCES ON SEMANTIC VIEW SNOWMART_ANALYSIS TO ROLE SNOWMART_VIEWER;
