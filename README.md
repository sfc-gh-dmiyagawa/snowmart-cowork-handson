# SnowMart × CoWork ハンズオン（2.5時間）

架空のコンビニチェーン「スノーマート」の出店先を決めるシナリオで、**AI 関数でデータを整え、CoWork を作り、PowerPoint・PDF・HTML・ダッシュボードを作って共有し、そのやり方をスキルとして配るところまで**を一気通貫で体験するハンズオンです。

## ストーリー

店舗開発部から、データチームのあなたに依頼が届きます。

> 下期の出店枠は残り2つ。次の出店先を決めて、
> ① 経営会議用の PowerPoint、② 出店稟議書（PDF）、③ 全社向けの出店検討レポート（HTML）を作ってほしい。
> 店舗開発部が毎週見るダッシュボードも用意して、このやり方を他エリアの担当も使えるようにしてほしい。

候補物件は20件。**評価点だけで並べると1位は「熊本 通町筋」**ですが、社内文書（PDF）を読むと……。数値と文書の両方を見ないと正解にたどり着けない作りになっています。

## 構成とタイムライン

| # | パート | やること | 分 |
|---|---|---|---|
| 0 | オープニング・環境確認 | セットアップの結果を確認し、CoWork を開く | 10 |
| 1 | AI 関数で「顧客の声」を整える | AI_SENTIMENT / AI_CLASSIFY / AI_AGG。結果をテーブルに保存 | 15 |
| 2 | CoWork の材料を作る | PDF を AI_PARSE_DOCUMENT で読み込み → Cortex Search。セマンティックビュー | 20 |
| 3 | CoWork を作る | エージェント（数値・文書・コード実行）を作り、CoWork に追加し、使う人に共有 | 15 |
| 4 | CoWork で分析して資料を出す | 推奨 → PowerPoint（テンプレート使用）・PDF・HTML → HTML を公開・共有 | 25 |
| 5 | ダッシュボード | Workspaces の CoCo で作る → 公開・共有 → CoWork でタイルに質問 | 25 |
| 6 | スキルを作って共有する | ユーザースキル → エージェントスキル（全員に効く）→ Skills Catalog | 25 |
| 7 | まとめ | 作ったものの一覧、本番に持っていくときの注意 | 10 |
| | 予備 | | 5 |

参加者はエンジニアと業務ユーザーの混在を想定しています。SQL はすべてコピーして実行するだけで動き、手順書の各パートに「作る人」「使う人」の見どころを書いています。

## 資料

| ファイル | 内容 |
|---|---|
| [docs/handson_guide.md](docs/handson_guide.md) | **参加者向けの手順書**（パート0〜7） |
| [docs/instructor_script.md](docs/instructor_script.md) | 講師台本（トーク、時間配分、つまずきやすい所、リカバリー） |
| [docs/prereq_check.md](docs/prereq_check.md) | 講師の事前チェック（イベント用トライアルで使える機能の確認） |
| [setup/setup.sql](setup/setup.sql) | 参加者が最初に1回実行するセットアップ |
| [setup/cleanup.sql](setup/cleanup.sql) | 片付け |
| [sql/](sql/) | パートごとの SQL（Part 1・2・3・6） |
| [skills/](skills/) | スキル2つ（出店稟議書のエージェントスキル、エリア別ブリーフのユーザースキル見本） |
| [dashboard/](dashboard/) | ダッシュボードの依頼文と、予備の .dash |
| [data/](data/) | CSV・PDF・PowerPoint テンプレート |
| [backup/](backup/) | 事前に作った PPT・PDF・HTML（生成に失敗したとき用） |
| [tools/](tools/) | データ・PDF・テンプレートの生成スクリプト、講師用の確認スクリプト |

## 前提条件

- Snowflake アカウント（AWS 東京リージョン、Enterprise 以上を推奨）と ACCOUNTADMIN ロール
- **AI 機能（CoWork・Cortex Agents・AI 関数・CoCo）が使えること**
  - セルフサービスのトライアルアカウントは、クレジットカードを登録しないと AI 機能が使えません。ハンズオンでは Snowflake が払い出すイベント用のトライアルアカウントを使います
- ブラウザは Chrome を推奨

当日前に講師が [docs/prereq_check.md](docs/prereq_check.md) で、各機能が使えることを確かめてください。いくつかの機能は Preview です（ダッシュボード、HTML レポートの artifact、Skills Catalog）。

## 使っている機能とステータス（2026年12月時点）

| 機能 | ステータス | パート |
|---|---|---|
| Cortex AI 関数（AI_SENTIMENT / AI_CLASSIFY / AI_AGG / AI_FILTER / AI_PARSE_DOCUMENT） | GA | 1, 2 |
| Cortex Search | GA | 2 |
| セマンティックビュー | GA | 2 |
| Cortex Agents・Snowflake CoWork | GA | 3, 4 |
| Cortex Agent のコード実行ツール | GA（2026/10/5） | 3, 4 |
| CoWork のドキュメント生成（PDF / Word / PowerPoint / HTML） | GA（2026/10/14） | 4 |
| HTML レポート・ダッシュボードの artifact と共有 | Preview | 4, 5 |
| Snowflake Dashboards | Open Preview | 5 |
| CoWork のユーザースキル・エージェントスキル | エージェントスキルの Cortex Extension 参照は GA（2026/8/26） | 6 |
| Skills Catalog（スキルとプラグインの共有） | Open Preview（アカウントごとに順次提供） | 6 |

## データ

すべてハンズオン用の架空データです。

| テーブル | 件数 | 内容 |
|---|---|---|
| SNOWMART_STORES | 500 | 既存店舗 |
| COMPETITOR_STORES | 1,000 | 競合コンビニ |
| AREA_MASTER | 50 | エリア（市区町村） |
| DAILY_SALES | 365,500 | 既存店の日次売上（2024-01-01〜2025-12-31） |
| CUSTOMER_REVIEWS | 500 | 顧客レビュー |
| CANDIDATE_SITES | 20 | 出店候補物件（評価点・賃料・想定日販など） |

| PDF（data/docs/） | 内容 |
|---|---|
| guideline_2026.pdf | 出店ガイドライン（2026年度版）：必須条件・回避条件・評価方法・賃料の基準 |
| committee_minutes_2026_11.pdf | 出店審査委員会 議事録（2026年11月）：賃料基準の厳格化、災害リスク物件の見送り、空白エリアの優先 |
| site_survey_*.pdf（4本） | 現地調査報告：候補物件ごとの人の流れ・競合・リスク・総合所見 |

PowerPoint テンプレート：[data/templates/snowmart_template.pptx](data/templates/snowmart_template.pptx)（Part 4 で CoWork に添付します）

## データを作り直すとき

```bash
python3 tools/generate_base_data.py        # 店舗・競合・エリア・日次売上・レビュー
python3 tools/generate_handson_assets.py   # 候補物件・PDF・PowerPoint テンプレート
python3 tools/sync_part6.py                # Part 3 のエージェント定義を Part 6 にそろえる
python3 dashboard/build_backup_dash.py     # 予備ダッシュボード
```

PDF には [BIZ UDGothic](https://fonts.google.com/specimen/BIZ+UDGothic)（SIL Open Font License）を埋め込んでいます。スクリプトの初回実行時に自動でダウンロードします。
