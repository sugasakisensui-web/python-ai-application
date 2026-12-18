"""Gemini API の呼び出し。画面側は stream_text と GeminiError だけを使う。"""

from __future__ import annotations

from collections.abc import Iterator

from google import genai

# 表示名 -> モデルID。先頭が既定値。
MODELS: dict[str, str] = {
    # 非推奨モデル。Google側で gemini-3.5-flash-lite に転送される（2026年12月時点）。
    "Gemini 2.5 Flash": "gemini-2.5-flash",
    "Gemini 4 Hydrogen（無料枠あり）": "gemini-4-hydrogen",
    "Gemini 3.8 Flash（無料枠あり）": "gemini-3.8-flash",
    "Gemini 3.5 Flash-Lite（軽量・無料枠あり）": "gemini-3.5-flash-lite",
    "Gemini 4 Carbon（高性能・有料のみ）": "gemini-4-carbon",
}

# Gemini 4 / 3.6以降は temperature を無視するため、調整できるのは思考の深さだけ。
THINKING_LEVELS: dict[str, str] = {"速さ優先": "low", "バランス": "medium", "じっくり": "high"}

TIMEOUT_MS = 180_000


class GeminiError(Exception):
    """画面にそのまま表示できるメッセージを持つエラー。"""


def _to_message(exc: Exception) -> str:
    # Interactions API の例外クラスは非公開モジュールにあるため、型ではなく status_code で判別する。
    status = getattr(exc, "status_code", None)
    detail = str(exc)
    if "API_KEY_INVALID" in detail or status == 401:
        return "APIキーが無効です。キーを確認してください。"
    if status == 403:
        return "このAPIキーには、選択したモデルを使う権限がありません。"
    if status == 404:
        return "選択したモデルが見つかりません。別のモデルを選んでください。"
    if status == 429:
        return "利用上限に達しました。しばらく待つか、別のモデルを選んでください。"
    if status is not None and status >= 500:
        return "Gemini側で一時的な障害が起きています。少し待って再実行してください。"
    if status is not None:
        return f"Gemini APIがエラーを返しました（{status}）: {detail[:300]}"
    return f"Gemini APIと通信できませんでした（{type(exc).__name__}）: {detail[:300]}"


def stream_text(
    *, api_key: str, model: str, system_instruction: str, prompt: str, thinking_level: str
) -> Iterator[str]:
    """生成されたテキストを届いた順に返す。途中で失敗した場合も GeminiError を送出する。"""
    status = None
    has_text = False
    try:
        client = genai.Client(api_key=api_key, http_options={"timeout": TIMEOUT_MS})
        stream = client.interactions.create(
            model=model,
            input=prompt,
            system_instruction=system_instruction,
            generation_config={"thinking_level": thinking_level},
            stream=True,
            store=False,  # メール等を扱うため、やり取りをサーバーに保存しない
        )
        for event in stream:
            if event.event_type == "step.delta" and event.delta.type == "text":
                if event.delta.text:
                    has_text = True
                    yield event.delta.text
            elif event.event_type == "error":
                message = event.error.message if event.error else None
                raise GeminiError(f"生成中にエラーが起きました: {message or '詳細不明'}")
            elif event.event_type == "interaction.completed":
                status = event.interaction.status
    except GeminiError:
        raise
    except Exception as exc:
        raise GeminiError(_to_message(exc)) from exc

    if status != "completed":
        raise GeminiError("生成が最後まで完了しませんでした。文章が途中で切れている可能性があります。")
    if not has_text:
        raise GeminiError("文章が返ってきませんでした。入力内容を変えて再実行してください。")
