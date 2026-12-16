-- =============================================================
-- SnowMart × CoWork ハンズオン：セットアップ（参加者が最初に1回だけ実行）
-- =============================================================
-- Workspaces で新しい SQL ファイルを作り、この内容を貼り付けて「Run all」で上から順に実行します。
-- GitHub から CSV と PDF を自動で取り込むので、ファイルのアップロードは不要です（所要 2〜3分）。
--
-- 作るもの
--   ウェアハウス SNOWMART_WH
--   データベース SNOWMART_COWORK_DB ／ スキーマ SNOWMART
--     テーブル  : SNOWMART_STORES / COMPETITOR_STORES / AREA_MASTER / DAILY_SALES / CUSTOMER_REVIEWS / CANDIDATE_SITES
--     ステージ  : RAW_STAGE（CSV）, DOCS_STAGE（PDF。CoWork の引用から開く）
--     Git 連携  : SNOWMART_COWORK_REPO（このリポジトリ。スキルもここから読む）
--   ロール SNOWMART_VIEWER（店舗開発部＝「使う人」。共有の確認に使う）
--   CoWork オブジェクト（なければ作る）
--
-- ハンズオン中に参加者が作るもの（このファイルには含めない）
--   Part 1  REVIEW_INSIGHTS（AI 関数で分析したレビュー）
--   Part 2  DOC_CHUNKS / SNOWMART_DOC_SEARCH（Cortex Search）/ SNOWMART_ANALYSIS（セマンティックビュー）
--   Part 3  SNOWMART_AGENT（Cortex Agent）→ CoWork に追加
-- =============================================================

-- -------------------------------------------------------------
-- Step 1: ロールとウェアハウス
-- -------------------------------------------------------------
USE ROLE ACCOUNTADMIN;

CREATE WAREHOUSE IF NOT EXISTS SNOWMART_WH
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE
  COMMENT = 'SnowMart x CoWork ハンズオン';
USE WAREHOUSE SNOWMART_WH;

-- 東京リージョンにないモデルも使えるようにする（CoWork・エージェントの品質のため）
ALTER ACCOUNT SET CORTEX_ENABLED_CROSS_REGION = 'ANY_REGION';

-- -------------------------------------------------------------
-- Step 2: データベース・スキーマ・ステージ
-- -------------------------------------------------------------
CREATE OR REPLACE DATABASE SNOWMART_COWORK_DB COMMENT = 'SnowMart x CoWork ハンズオン';
CREATE OR REPLACE SCHEMA SNOWMART_COWORK_DB.SNOWMART;
USE SCHEMA SNOWMART_COWORK_DB.SNOWMART;

CREATE OR REPLACE STAGE RAW_STAGE
  DIRECTORY = (ENABLE = TRUE)
  COMMENT = 'CSV データ';

-- AI_PARSE_DOCUMENT と CoWork の文書ビューアーはサーバー側暗号化のステージを使う
CREATE OR REPLACE STAGE DOCS_STAGE
  ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE')
  DIRECTORY = (ENABLE = TRUE)
  COMMENT = '社内文書（出店ガイドライン・審査委員会議事録・現地調査報告）';

-- -------------------------------------------------------------
-- Step 3: GitHub 連携（公開リポジトリなので認証は不要）
-- -------------------------------------------------------------
CREATE OR REPLACE API INTEGRATION SNOWMART_COWORK_GIT_INTEGRATION
  API_PROVIDER = git_https_api
  API_ALLOWED_PREFIXES = ('https://github.com/sfc-gh-dmiyagawa/')
  ENABLED = TRUE;

CREATE OR REPLACE GIT REPOSITORY SNOWMART_COWORK_REPO
  API_INTEGRATION = SNOWMART_COWORK_GIT_INTEGRATION
  ORIGIN = 'https://github.com/sfc-gh-dmiyagawa/snowmart-cowork-handson.git';

ALTER GIT REPOSITORY SNOWMART_COWORK_REPO FETCH;

-- -------------------------------------------------------------
-- Step 4: GitHub から CSV と PDF をステージにコピー
-- -------------------------------------------------------------
COPY FILES INTO @RAW_STAGE
  FROM @SNOWMART_COWORK_REPO/branches/main/data/
  PATTERN = '.*[.]csv';

COPY FILES INTO @DOCS_STAGE
  FROM @SNOWMART_COWORK_REPO/branches/main/data/docs/;

ALTER STAGE DOCS_STAGE REFRESH;

LIST @RAW_STAGE;
LIST @DOCS_STAGE;

-- -------------------------------------------------------------
-- Step 5: テーブル作成
-- -------------------------------------------------------------
CREATE OR REPLACE TABLE SNOWMART_STORES (
    STORE_ID         VARCHAR(10)  COMMENT '店舗ID（S001〜S500）',
    STORE_NAME       VARCHAR(100) COMMENT '店舗名',
    PREFECTURE       VARCHAR(20)  COMMENT '都道府県',
    CITY             VARCHAR(50)  COMMENT '市区町村',
    LATITUDE         FLOAT,
    LONGITUDE        FLOAT,
    STORE_TYPE       VARCHAR(10)  COMMENT '直営 / FC',
    FLOOR_AREA_SQM   INT          COMMENT '売場面積（平方メートル）',
    OPEN_DATE        DATE         COMMENT '開店日',
    NEAREST_STATION  VARCHAR(100) COMMENT '最寄り駅'
) COMMENT = 'スノーマートの既存店舗（500店）';

CREATE OR REPLACE TABLE COMPETITOR_STORES (
    COMPETITOR_ID    VARCHAR(10),
    CHAIN_NAME       VARCHAR(50)  COMMENT '競合チェーン名',
    PREFECTURE       VARCHAR(20),
    CITY             VARCHAR(50),
    LATITUDE         FLOAT,
    LONGITUDE        FLOAT,
    FLOOR_AREA_SQM   INT
) COMMENT = '競合コンビニの店舗（1,000店）';

CREATE OR REPLACE TABLE AREA_MASTER (
    AREA_ID                   VARCHAR(10),
    PREFECTURE                VARCHAR(20),
    CITY                      VARCHAR(50),
    POPULATION                INT     COMMENT '人口',
    HOUSEHOLDS                INT     COMMENT '世帯数',
    DAYTIME_POPULATION_RATIO  FLOAT   COMMENT '昼間人口比率',
    AVG_ANNUAL_INCOME         INT     COMMENT '平均年収（円）',
    AREA_TYPE                 VARCHAR(20) COMMENT 'オフィス街 / 商業地 / 駅前繁華街 / 住宅地 / 郊外'
) COMMENT = 'エリア（市区町村）マスタ（50エリア）';

CREATE OR REPLACE TABLE DAILY_SALES (
    STORE_ID          VARCHAR(10),
    SALES_DATE        DATE,
    SALES_AMOUNT      INT  COMMENT '日販（円）',
    CUSTOMER_COUNT    INT  COMMENT '来客数',
    AVG_UNIT_PRICE    FLOAT COMMENT '客単価（円）',
    FOOD_SALES        INT,
    BEVERAGE_SALES    INT,
    DAILY_GOODS_SALES INT
) COMMENT = '既存店の日次売上（2024-01-01〜2025-12-31）';

CREATE OR REPLACE TABLE CUSTOMER_REVIEWS (
    REVIEW_ID           VARCHAR(10),
    STORE_ID            VARCHAR(10),
    REVIEW_DATE         DATE,
    RATING              INT  COMMENT '星評価（1〜5）',
    REVIEW_TEXT         VARCHAR(1000),
    REVIEWER_AGE_GROUP  VARCHAR(20)
) COMMENT = '顧客レビュー（500件）';

CREATE OR REPLACE TABLE CANDIDATE_SITES (
    SITE_ID                   VARCHAR(10)  COMMENT '候補物件ID（C01〜C20）',
    SITE_NAME                 VARCHAR(100) COMMENT '候補物件名',
    PREFECTURE                VARCHAR(20),
    CITY                      VARCHAR(50),
    ADDRESS_HINT              VARCHAR(200) COMMENT '所在地（おおよそ）',
    NEAREST_STATION           VARCHAR(100),
    WALK_MINUTES              INT          COMMENT '最寄り駅から徒歩（分）',
    ACCESS_TYPE               VARCHAR(20)  COMMENT '駅近 / 幹線道路沿い',
    LATITUDE                  FLOAT,
    LONGITUDE                 FLOAT,
    FLOOR_AREA_SQM            INT,
    MONTHLY_RENT_JPY          INT          COMMENT '月額賃料（円）',
    TRADE_AREA_POPULATION     INT          COMMENT '商圏人口（半径500m）',
    DAYTIME_POPULATION        INT          COMMENT '昼間人口（半径500m）',
    COMPETITORS_500M          INT          COMMENT '半径500mの競合店数',
    NEAREST_OWN_STORE_ID      VARCHAR(10)  COMMENT '最寄りの既存店',
    NEAREST_OWN_STORE_M       INT          COMMENT '最寄りの既存店までの距離（m）。NULL は近くに既存店なし',
    CLOSURES_3Y               INT          COMMENT '過去3年のコンビニ閉店数（半径500m）',
    PARKING_SPACES            INT,
    CAN_OPERATE_24H           BOOLEAN,
    EXPECTED_DAILY_SALES_JPY  INT          COMMENT '想定日販（円）',
    SCORE_POPULATION          INT          COMMENT '評価点：商圏人口・昼間人口（20点満点）',
    SCORE_COMPETITION         INT          COMMENT '評価点：競合密度（20点満点）',
    SCORE_DISTANCE            INT          COMMENT '評価点：既存店との距離（20点満点）',
    SCORE_INCOME              INT          COMMENT '評価点：所得水準（20点満点）',
    SCORE_ACCESS              INT          COMMENT '評価点：立地アクセス（20点満点）',
    TOTAL_SCORE               INT          COMMENT '評価点の合計（100点満点、80点以上が審査対象）',
    SURVEY_DATE               DATE         COMMENT '現地調査日',
    SURVEYOR                  VARCHAR(20)  COMMENT '調査担当',
    STATUS                    VARCHAR(20)  COMMENT '審査の状況'
) COMMENT = '出店候補物件（20件）。災害リスクや審査委員会の決定は現地調査報告・議事録（PDF）に書かれている';

-- -------------------------------------------------------------
-- Step 6: データロード
-- -------------------------------------------------------------
CREATE OR REPLACE FILE FORMAT CSV_FORMAT
  TYPE = 'CSV' FIELD_OPTIONALLY_ENCLOSED_BY = '"' SKIP_HEADER = 1 EMPTY_FIELD_AS_NULL = TRUE;

COPY INTO SNOWMART_STORES   FROM @RAW_STAGE/snowmart_stores.csv   FILE_FORMAT = CSV_FORMAT;
COPY INTO COMPETITOR_STORES FROM @RAW_STAGE/competitor_stores.csv FILE_FORMAT = CSV_FORMAT;
COPY INTO AREA_MASTER       FROM @RAW_STAGE/area_master.csv       FILE_FORMAT = CSV_FORMAT;
COPY INTO DAILY_SALES       FROM @RAW_STAGE/daily_sales.csv       FILE_FORMAT = CSV_FORMAT;
COPY INTO CUSTOMER_REVIEWS  FROM @RAW_STAGE/customer_reviews.csv  FILE_FORMAT = CSV_FORMAT;
COPY INTO CANDIDATE_SITES   FROM @RAW_STAGE/candidate_sites.csv   FILE_FORMAT = CSV_FORMAT;

-- -------------------------------------------------------------
-- Step 7: CoWork オブジェクト（アカウントに1つ。なければ作る）
-- -------------------------------------------------------------
CREATE SNOWFLAKE INTELLIGENCE IF NOT EXISTS SNOWFLAKE_INTELLIGENCE_OBJECT_DEFAULT;

-- -------------------------------------------------------------
-- Step 8: 「使う人」のロール（店舗開発部）
-- -------------------------------------------------------------
-- データの参照だけを許すロール。エージェント・検索・ダッシュボード・レポートは各 Part で共有する
CREATE ROLE IF NOT EXISTS SNOWMART_VIEWER COMMENT = '店舗開発部（使う人）';
GRANT USAGE ON WAREHOUSE SNOWMART_WH TO ROLE SNOWMART_VIEWER;
GRANT USAGE ON DATABASE SNOWMART_COWORK_DB TO ROLE SNOWMART_VIEWER;
GRANT USAGE ON SCHEMA SNOWMART_COWORK_DB.SNOWMART TO ROLE SNOWMART_VIEWER;
GRANT SELECT ON ALL TABLES IN SCHEMA SNOWMART_COWORK_DB.SNOWMART TO ROLE SNOWMART_VIEWER;
GRANT SELECT ON FUTURE TABLES IN SCHEMA SNOWMART_COWORK_DB.SNOWMART TO ROLE SNOWMART_VIEWER;
GRANT READ ON STAGE DOCS_STAGE TO ROLE SNOWMART_VIEWER;
GRANT USAGE ON SNOWFLAKE INTELLIGENCE SNOWFLAKE_INTELLIGENCE_OBJECT_DEFAULT TO ROLE SNOWMART_VIEWER;
GRANT ROLE SNOWMART_VIEWER TO ROLE SYSADMIN;

-- -------------------------------------------------------------
-- Step 9: 確認（期待値をコメントに記載）
-- -------------------------------------------------------------
SELECT 'SNOWMART_STORES' AS TABLE_NAME, COUNT(*) AS ROW_COUNT FROM SNOWMART_STORES  -- 500
UNION ALL SELECT 'COMPETITOR_STORES', COUNT(*) FROM COMPETITOR_STORES               -- 1,000
UNION ALL SELECT 'AREA_MASTER',       COUNT(*) FROM AREA_MASTER                     -- 50
UNION ALL SELECT 'DAILY_SALES',       COUNT(*) FROM DAILY_SALES                     -- 365,500
UNION ALL SELECT 'CUSTOMER_REVIEWS',  COUNT(*) FROM CUSTOMER_REVIEWS                -- 500
UNION ALL SELECT 'CANDIDATE_SITES',   COUNT(*) FROM CANDIDATE_SITES                 -- 20
UNION ALL SELECT 'DOCS_STAGE (PDF)',  COUNT(*) FROM DIRECTORY(@DOCS_STAGE);         -- 6

SELECT '【セットアップ完了】Part 1 に進んでください' AS STATUS;
