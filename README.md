# anime-radar-tokyo

Instagram **@anime.radar.tokyo** の投稿を毎朝自動で作り、Bufferに下書き登録するための仕組み。

## 毎朝の流れ
1. Claudeのスケジュールタスクが起動（Mac不要）
2. 台帳（`ledger/`）を見て今日のテーマを決める
3. メーカー公式・販売店から商品情報と画像を集める（`sources.yaml`）
4. `render.py` で投稿画像を作り、品質チェック
5. 画像を `media/日付/` に保存して公開URL化
6. Bufferに下書き登録
7. 台帳とレポート（`reports/日付.md`）を更新

オーナーはBufferアプリで下書きを確認し、公開・予約するだけ。

## 主なファイル
| ファイル | 役割 |
|---|---|
| `.claude/skills/merch-rules/SKILL.md` | 投稿ルール（ブランド・価格表記・画像・キャプション） |
| `.claude/skills/merch-daily/SKILL.md` | 毎朝の作業手順 |
| `render.py` | 投稿画像の生成（ネオン調テンプレート、品質チェック付き） |
| `ledger.py` / `ledger/*.csv` | 商品・投稿の台帳、重複チェック |
| `sources.yaml` | 情報源リスト |
| `reports/` | 毎日の実行レポート |

フォントは Inter（SIL Open Font License）。
