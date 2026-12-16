-- =============================================================
-- SnowMart × CoWork ハンズオン：片付け
-- =============================================================
-- 今日作ったものを削除します。イベント用トライアルアカウントをそのまま返す場合は実行不要です。
-- artifact（HTML レポート・ダッシュボード）は SQL では作れませんが、id を指定して削除できます（4-5 の SHOW ARTIFACTS で確認）。
-- =============================================================
USE ROLE ACCOUNTADMIN;

-- CoWork からエージェントを外す（エージェントを DROP する前に）
ALTER SNOWFLAKE INTELLIGENCE SNOWFLAKE_INTELLIGENCE_OBJECT_DEFAULT DROP AGENT SNOWMART_COWORK_DB.SNOWMART.SNOWMART_AGENT;

-- artifact を削除する場合（id は SHOW ARTIFACTS で確認）
-- DROP ARTIFACT "<HTML レポートの id>";
-- DROP ARTIFACT "<ダッシュボードの id>";

-- データベースごと削除（テーブル・ステージ・検索サービス・セマンティックビュー・エージェント・Git 連携を含む）
DROP DATABASE IF EXISTS SNOWMART_COWORK_DB;

DROP API INTEGRATION IF EXISTS SNOWMART_COWORK_GIT_INTEGRATION;
DROP WAREHOUSE IF EXISTS SNOWMART_WH;

-- パート7で「使う人」のユーザーを作った場合
DROP USER IF EXISTS SNOWMART_MANAGER;
DROP ROLE IF EXISTS SNOWMART_VIEWER;

-- CoWork のユーザースキル（area-candidate-brief）は、CoWork の Capabilities > Skills から削除します
