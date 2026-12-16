-- =============================================================
-- Part 1：AI 関数で「顧客の声」を整える（15分）
-- =============================================================
-- ゴール：500件のレビューを SQL だけで分析し、結果を REVIEW_INSIGHTS テーブルに保存する。
--         このテーブルは Part 2 でセマンティックビューに入れ、CoWork から「店舗の評判」を聞けるようにする。
-- 進め方：上から1文ずつ実行（Cmd/Ctrl + Enter）。【作る人】は全部、【使う人】は ★ の付いた文だけでもよい
-- =============================================================
USE ROLE ACCOUNTADMIN;
USE WAREHOUSE SNOWMART_WH;
USE SCHEMA SNOWMART_COWORK_DB.SNOWMART;

-- ★ 1-1. 感情分析（AI_SENTIMENT）：positive / negative / neutral / mixed を返す
SELECT REVIEW_ID, RATING, LEFT(REVIEW_TEXT, 40) AS REVIEW_PREVIEW,
       AI_SENTIMENT(REVIEW_TEXT):categories[0]:sentiment::VARCHAR AS SENTIMENT
FROM CUSTOMER_REVIEWS
ORDER BY RATING
LIMIT 10;

-- 1-2. 観点別の感情（接客・品揃え・価格・清潔さ）
SELECT REVIEW_ID, LEFT(REVIEW_TEXT, 40) AS REVIEW_PREVIEW,
       AI_SENTIMENT(REVIEW_TEXT, ['接客', '品揃え', '価格', '清潔さ']) AS ASPECT_SENTIMENT
FROM CUSTOMER_REVIEWS
WHERE RATING <= 2
LIMIT 5;

-- ★ 1-3. 低評価レビューの共通点を1つの文章にまとめる（AI_AGG）
SELECT AI_AGG(
    REVIEW_TEXT,
    'これらは低評価のコンビニ店舗レビューです。顧客が不満に感じている共通点を3つ、日本語で簡潔に箇条書きにしてください。'
) AS NEGATIVE_REVIEW_SUMMARY
FROM CUSTOMER_REVIEWS
WHERE RATING <= 2;

-- 1-4. 自然言語の条件で行を絞る（AI_FILTER）
SELECT REVIEW_ID, STORE_ID, RATING, LEFT(REVIEW_TEXT, 60) AS REVIEW_PREVIEW
FROM CUSTOMER_REVIEWS
WHERE AI_FILTER(PROMPT('次のコンビニ店舗レビューは、レジ待ちや品切れなど店舗運営への不満を含みますか？: {0}', REVIEW_TEXT))
LIMIT 10;

-- ★ 1-5. 分析結果をテーブルに保存する（感情＋カテゴリ）。500件で約1分
--      ここで作った列は、Part 3 のエージェントが「どの店舗に何の不満が多いか」に答えるときに使う
CREATE OR REPLACE TABLE REVIEW_INSIGHTS
  COMMENT = '顧客レビューに AI_SENTIMENT と AI_CLASSIFY をかけた結果（Part 1 で作成）'
AS
SELECT
    REVIEW_ID,
    STORE_ID,
    REVIEW_DATE,
    RATING,
    REVIEW_TEXT,
    REVIEWER_AGE_GROUP,
    AI_SENTIMENT(REVIEW_TEXT):categories[0]:sentiment::VARCHAR AS SENTIMENT,
    AI_CLASSIFY(
        REVIEW_TEXT,
        ['接客・サービス', '品揃え・商品', '立地・アクセス', '店内環境・清潔さ', '価格・レジ待ち']
    ):labels[0]::VARCHAR AS CATEGORY
FROM CUSTOMER_REVIEWS;

-- ★ 1-6. 保存した結果を集計する（ここからは AI 関数を呼ばないので速い）
SELECT CATEGORY,
       COUNT(*) AS REVIEWS,
       ROUND(AVG(IFF(SENTIMENT = 'negative', 1, 0)) * 100, 1) AS NEGATIVE_PCT
FROM REVIEW_INSIGHTS
GROUP BY CATEGORY
ORDER BY NEGATIVE_PCT DESC;

-- 1-7. 都道府県別のネガティブ率（Part 4 で CoWork に同じことを日本語で聞く）
SELECT s.PREFECTURE,
       COUNT(*) AS REVIEWS,
       ROUND(AVG(IFF(r.SENTIMENT = 'negative', 1, 0)) * 100, 1) AS NEGATIVE_PCT
FROM REVIEW_INSIGHTS r
JOIN SNOWMART_STORES s ON r.STORE_ID = s.STORE_ID
GROUP BY s.PREFECTURE
HAVING COUNT(*) >= 10
ORDER BY NEGATIVE_PCT DESC;
