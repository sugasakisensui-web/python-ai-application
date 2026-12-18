# Streamlitで作るAIライティングツール：app.pyを読み解く

`app.py` は約200行ありますが、役割は1つ、**画面を作ること**です。レストランにたとえると、3つのファイルはこう分担しています。

| ファイル | 役割 | たとえ |
| --- | --- | --- |
| `app.py` | 入力を受け取り、結果を見せる | ホール係 |
| `writing_tools.py` | ツールごとの入力欄とAIへの指示文 | メニュー表 |
| `gemini_client.py` | Geminiに文章を作ってもらう | 厨房への窓口 |

## まず知っておきたいStreamlitの性質

Streamlitは、ボタンを押すなどの操作をするたびに、**`app.py` を上から下まで実行し直します**。そのため、普通の変数に入れた値は毎回消えます。

残したいものは `st.session_state` という「メモ帳」に書きます。このアプリでは、生成結果と履歴を入れています。

## 全体の流れ：main()

読み始めは、一番下の `main()` がおすすめです。要点だけ抜き出すと、こうなります。

```python
init_state()                        # ① メモ帳を準備
tool, settings = render_sidebar()   # ② 左のメニューを表示
values = render_form(tool)          # ③ 入力フォームを表示
if values is not None:              # ④ 「生成する」が押されたら
    generate(...)                   #    文章を作る（必須項目の確認後）
render_result(tool, settings)       # ⑤ 結果を表示
```

残りの関数は、この各段階の中身です。

## ① init_state()：メモ帳の準備

結果と履歴の置き場所を作ります。少し不思議なのが次の行です。

```python
st.session_state[key] = st.session_state[key]
```

同じ値を入れ直すだけに見えますが、意味があります。Streamlitは**画面に出ていない入力欄の値を捨てる**ため、書き戻さないと、別のツールに切り替えたときに入力が消えてしまいます。

## ② render_sidebar()：左のメニュー

ツール、モデル、考える深さ、APIキー、履歴を表示し、「選ばれたツール」と「設定」を返します。APIキーは、画面に入力があればそれを使い、なければ `.env` のキーを使います。

```python
"api_key": typed_key.strip() or env_key,
```

## ③ render_form()：入力フォーム

ツールは9種類ありますが、フォームを作る関数は1つだけです。

```python
for field in tool.fields:
    if field.kind == "textarea":
        ...  # 複数行の入力欄
    elif field.kind == "select":
        ...  # 選択肢
    else:
        ...  # 1行の入力欄
```

メニュー表に書かれた項目を順に見て、種類に合う入力欄を置いています。だから、`writing_tools.py` にツールを足すだけで画面も増えます。

また、`st.form` で囲んでいるので、入力の途中では再実行されず、ボタンを押したときにまとめて送られます。

## ④ generate()：文章を作る

このアプリの中心です。

```python
for chunk in stream_text(...):
    text += chunk
    area.markdown(to_preview(text))
```

Geminiの文章は少しずつ届きます。届いた分（`chunk`）をつなげて表示し直すので、文字が流れるように見えます。

生成後は、結果と履歴をメモ帳に保存し、`st.rerun()` で画面を描き直します。途中でエラーが起きても、**届いた分の文章は残します**。

## ⑤ render_result()：結果を見せる

メモ帳から結果を取り出し、プレビュー、コピー用テキスト、文字数、保存ボタンを表示します。

下の「この結果を修正する」では、**元の入力、今の文章、修正依頼**の3つをまとめて送ります。Gemini側にやり取りを保存しない設定なので、毎回すべて伝える必要があるからです。

## まとめ

- Streamlitは操作のたびに全体を実行し直す
- 残したい値は `st.session_state` に入れる
- 「入力 → 生成 → 保存 → 表示」の順に動く

理解を深めるには、小さく変えてみるのが一番です。たとえば `HISTORY_LIMIT = 20` を `5` にすると、履歴が5件までになります。

## 補足：起動方法

`app.py` を直接実行しても、アプリは正しく起動しません。Streamlitを通す必要があるため、プロジェクトのフォルダで次を実行します。

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```
