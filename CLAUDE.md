# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

個人用のAIライティングツール(Python / Streamlit / Gemini API)。データベースと認証は意図的に持たない。UI文言、コメント、READMEは日本語で書く。

## コマンド(PowerShell、リポジトリ直下で実行)

ライブラリは `.venv` にだけ入っているため、必ず `.venv` のPythonを使う。

```powershell
# セットアップ
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env    # GEMINI_API_KEY を書く

# 起動
.\.venv\Scripts\python.exe -m streamlit run app.py

# テスト(APIキー不要・通信なし)
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest "tests/test_app.py::test_every_tool_generates[blog]"
```

`-m pytest` の形で実行する(リポジトリ直下を import パスに入れるため)。リンターとビルド手順はない。

## 構成

- `writing_tools.py`: ツールを宣言的に定義する。`TOOLS` に `Tool` を足すだけで、入力フォーム、必須チェック、プロンプト、テスト(`test_every_tool_generates`)に反映される。`COMMON_RULES` は全ツールのシステム指示に付く。
- `gemini_client.py`: Gemini呼び出しを閉じ込める。`app.py` が使うのは `stream_text`、`GeminiError`、`MODELS`、`THINKING_LEVELS` だけ。
- `app.py`: `Tool.fields` から画面を組み立てる。生成と修正依頼はどちらも `generate()` を通り、結果を `st.session_state` に保存して `st.rerun()` し、`render_result()` が表示する。

## 変更時の注意

### Gemini API
- `generate_content` ではなく Interactions API(`client.interactions.create`)を使う。
- Gemini 4 と 3.6以降は `temperature` / `top_p` / `top_k` を無視するため、調整は `thinking_level` で行う。
- メールなどを扱うため `store=False` にしている。その結果 `previous_interaction_id` は使えず、修正依頼では元の入力と現在の成果物を毎回プロンプトに含める。
- Interactions API の例外は `google.genai.errors.APIError` を継承しない。`_to_message` は型ではなく `status_code` で判別する。
- `stream_text` は本文を返した後でも `GeminiError` を送出しうる(途中で切れた場合など)。`generate()` は届いた分を残して警告を出す。

### Streamlit
- 表示していないウィジェットの値は破棄されるため、`init_state()` が入力欄の値を書き戻している。入力欄のキーは `widget_key()` で作る。
- モデルの出力を `st.markdown` に渡すときは `to_preview()` を通す(改行の保持と `$` の数式化防止)。コピーと保存には元のテキストを使う。
- 履歴と結果はセッション内だけに残る。
- 認証がないため、`.streamlit/config.toml` で `localhost` からのアクセスに限定している。

### デザイン(ニューモーフィズム)
- 配色は `.streamlit/config.toml` の `[theme]`、凹凸の影は `style.css`。背景色は両方にあるので、変えるときは揃える。config.toml の変更は再起動後に反映される。
- 「盛り上がり = 押せるもの・まとまり、くぼみ = 入力欄・選択中」で統一している。
- `style.css` は Streamlit 内部の `data-testid` に依存する。Streamlit を更新したら見た目を確認する(テストでは検出できない)。

### テスト
- `gemini_client.genai.Client` を偽物に差し替え、画面は Streamlit の `AppTest` で動かす。実際のGemini応答は検証していない。
