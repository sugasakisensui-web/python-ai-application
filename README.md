# AIライティングツール

Streamlit と Gemini API で作った、個人用のライティング支援アプリです。

| ツール | できること |
| --- | --- |
| 📝 ブログ記事作成 | テーマから見出し付きの記事を執筆 |
| ✉️ メール返信 | 受信メールと要点から返信文を作成 |
| 📨 メール新規作成 | 用件の箇条書きからメールを作成 |
| 📋 文章要約 | 箇条書き、文章、議事録風などで要約 |
| 🔍 文章校正 | 誤字脱字や表現を直し、変更点を表示 |
| 🔄 リライト | 文体や長さを変更 |
| 🌐 翻訳 | 自然な文章に翻訳 |
| 📱 SNS投稿文 | 媒体に合わせた投稿案を作成 |
| 💡 タイトル・構成案 | 記事のタイトルと見出し構成を提案 |

生成した結果は、追加の指示で修正したり、コピーやファイル保存をしたりできます。

## 準備（PowerShell）

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

[Google AI Studio](https://aistudio.google.com/apikey) でAPIキーを取得し、`.env` に書きます。

## 起動

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## 注意

- 無料枠では、入力内容がGoogleのサービス改善に使われることがあります。機密情報や個人情報の入力は避けてください。
- 履歴はブラウザのセッション中だけ残ります。必要な文章は保存してください。
- AIの文章には誤りが含まれることがあります。`【要確認: 〇〇】` の箇所と事実関係を確認してから使ってください。

## ファイル構成

- `app.py`: 画面
- `writing_tools.py`: 各ツールの入力欄と指示文。ツールの追加や調整はここ
- `gemini_client.py`: Gemini API の呼び出しとモデル一覧
- `tests/`: テスト（`.\.venv\Scripts\python.exe -m pytest`）
