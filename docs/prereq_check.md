# 講師の事前チェック（イベント用トライアルアカウント）

ハンズオンで使う機能の中には、Preview のものや、アカウントの設定・リージョンによって使えないものがあります。
**当日の1週間前まで**に、参加者に配るのと同じ種類のアカウントを1つ用意し、ここに書いた順に確かめてください。

## 1. アカウントの種類

- [ ] **イベント用のトライアル**であること（Snowflake がイベント・ワークショップ用に払い出すもの）
  - セルフサービスのトライアル（signup.snowflake.com で各自が作るもの）は、クレジットカードを登録しないと CoWork・Cortex Agents・AI 関数・CoCo が使えません
- [ ] リージョンが AWS 東京（AP_NORTHEAST_1）、エディションが Enterprise 以上

```sql
SELECT CURRENT_ACCOUNT(), CURRENT_REGION(), CURRENT_VERSION();
```

## 2. AI 関数とクロスリージョン推論

```sql
USE ROLE ACCOUNTADMIN;
SHOW PARAMETERS LIKE 'CORTEX_ENABLED_CROSS_REGION' IN ACCOUNT;   -- setup.sql が ANY_REGION にする
SELECT AI_COMPLETE('claude-sonnet-4-5', '1+1=? 数字だけ');        -- "2" が返れば OK
SELECT AI_SENTIMENT('とても良い店です'):categories[0]:sentiment::VARCHAR;  -- positive
```

- [ ] `... is not available for trial accounts` のエラーが出ない

## 3. CoWork とコード実行

```sql
SHOW SNOWFLAKE INTELLIGENCES;                                   -- 無ければ setup.sql が作る
SHOW PARAMETERS LIKE 'CORTEX_AGENT_SANDBOX_DEFAULT_ON' IN ACCOUNT;
```

- [ ] Snowsight の **AI & ML > Snowflake CoWork** が開ける
- [ ] `CORTEX_AGENT_SANDBOX_DEFAULT_ON` が false でも true でも、Part 3 のエージェント（code_execution を明示）は作れる。true のアカウントで作成エラーになる場合は、エラーメッセージを控えて相談

## 4. 通しリハーサル（setup → Part 3）

参加者と同じ手順で setup.sql と Part 1〜3 を実行し、時間を測ります（講師環境での実測：setup 約40秒、Part 1 約30秒、Part 2 約45秒、Part 3 約30秒）。

- [ ] setup の最後の件数が手順書どおり
- [ ] Part 2 の 2-5 で「熊本」の検索結果の上位に「C02 熊本 通町筋：リスク・懸念（重要）」が出る
- [ ] Part 3 の 3-5 で、議事録の決定事項3点が日本語で返る

講師の PC から確かめる場合（Snowflake CLI と接続名が必要）：

```bash
python3 tools/ask_agent.py -c <接続名> "次の出店先として、どの候補物件を推奨しますか？下期は残り2枠です。理由も教えて"
python3 tools/ask_agent.py -c <接続名> --role SNOWMART_VIEWER "C01 新潟駅南口の出店稟議書を作って"   # Part 6 の後
```

- [ ] 推奨が **C01 新潟駅南口 と C04 京都 烏丸御池**、除外に C02 熊本（浸水）と C05 三軒茶屋（賃料10.9%）が入る（実測 45〜51秒）

## 5. CoWork の画面での確認（必ず画面で）

SQL（DATA_AGENT_RUN）からの確認では、**同じスレッドで2回目以降にファイルの保存が失敗する**ことがありました（1回目は成功）。CoWork の画面で会話を続けた場合の挙動を、ここで確かめてください。

- [ ] Part 4 の質問1〜3が CoWork の画面で答えられ、引用から PDF が開ける
- [ ] 質問3の**続き**で、テンプレートを添付した PowerPoint が作れ、ダウンロードできる（実測 約2.5分）
- [ ] PowerPoint の表紙にテンプレートのデザインが使われている（本文スライドにはマスターの帯・ロゴが出ないことがある。講師台本の「話のつなぎ」参照）
- [ ] 稟議書 PDF・HTML レポートが作れ、日本語が文字化けしていない
- [ ] HTML レポートの **Publish artifact** で SNOWMART_VIEWER に共有できる

## 6. ダッシュボード（Open Preview）

- [ ] **Projects > Workspaces > + Add new > Dashboard** があり、CoCo に [dashboard/prompt.md](../dashboard/prompt.md) の依頼文で作れる（所要時間を測る）
- [ ] 予備の `dashboard/出店モニタリング_予備.dash` を Workspaces にアップロードして開け、全タイルが表示される
  - 講師環境で SQL は閲覧ロールで全件確認済み（`python3 dashboard/validate_dash.py ... -c <接続名>`）。**画面での描画は未確認**なので、ここで必ず見る
- [ ] **Publish artifact** で SNOWMART_VIEWER に共有でき、リンクが CoWork で開いてタイルに質問できる

## 7. スキル

- [ ] CoWork の **+ > Skills > Create new** があり、会話でユーザースキルを作って保存できる
- [ ] **Capabilities > Skills** で skills/area-candidate-brief フォルダをアップロードできる
- [ ] Part 6 の SQL でエージェントに Git のスキルが付き、新しいチャットで稟議書が所定書式になる（実測 80〜110秒。閲覧ロールでも確認済み）
- [ ] （講師デモ）CoCo の `/share-skill-and-plugin` で Skills Catalog に共有できる。Snowsight の **AI & ML > Skills and plugins** に表示される
  - Skills Catalog はアカウントごとに順次提供中。使えない場合は、講師の別アカウントで見せる

## 8. 参加者数とクレジット

- 1人あたり、エージェントへの質問は15〜20回、資料生成は5〜6回の想定です
- リハーサルの後に、消費量を確認して当日の人数分を見積もってください

```sql
SELECT SERVICE_TYPE, ROUND(SUM(CREDITS_USED), 2) AS CREDITS
FROM SNOWFLAKE.ACCOUNT_USAGE.METERING_DAILY_HISTORY
WHERE USAGE_DATE >= DATEADD('day', -2, CURRENT_DATE())
GROUP BY 1 ORDER BY 2 DESC;
```

## 9. GitHub

- [ ] setup.sql の Git 連携先（`https://github.com/sfc-gh-dmiyagawa/snowmart-cowork-handson.git`）が公開リポジトリで、参加者のアカウントから FETCH できる
