"""Gemini APIを偽物に差し替えたテスト（キー不要・通信なし）。"""

from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from streamlit.testing.v1 import AppTest

import gemini_client
from gemini_client import GeminiError, stream_text
from writing_tools import TOOLS

APP = str(Path(__file__).parents[1] / "app.py")


def delta(text):
    return NS(event_type="step.delta", delta=NS(type="text", text=text))


def completed(status="completed"):
    return NS(event_type="interaction.completed", interaction=NS(status=status))


@pytest.fixture
def api(monkeypatch):
    """events を返す偽クライアント。calls に送信内容が記録される。"""
    fake = NS(events=[delta("件名: テスト\n"), delta("本文 $100"), completed()], calls=[])

    def create(**kwargs):
        fake.calls.append(kwargs)
        if isinstance(fake.events, Exception):
            raise fake.events
        return iter(fake.events)

    monkeypatch.setattr(
        gemini_client.genai, "Client", lambda **kw: NS(interactions=NS(create=create))
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    return fake


def run_stream():
    return stream_text(
        api_key="k", model="m", system_instruction="s", prompt="p", thinking_level="low"
    )


def click(at, label):
    next(b for b in at.button if b.label == label).click()
    return at.run()


# --- ツール定義 ---


def test_tool_ids_are_unique():
    assert len({t.id for t in TOOLS}) == len(TOOLS)


def test_prompt_contains_only_filled_fields():
    blog = TOOLS[0]
    prompt = blog.build_prompt({"topic": " 猫 ", "audience": "  "})
    assert "## テーマ\n猫" in prompt
    assert "想定読者" not in prompt
    assert blog.missing_fields({"topic": " "}) == ["テーマ"]


# --- Gemini呼び出し ---


def test_stream_returns_text_and_does_not_store(api):
    assert "".join(run_stream()) == "件名: テスト\n本文 $100"
    assert api.calls[0]["store"] is False


@pytest.mark.parametrize(
    "events, expected",
    [
        ([delta("途中"), completed("incomplete")], "完了しませんでした"),
        ([delta("途中")], "完了しませんでした"),
        ([completed()], "返ってきませんでした"),
        ([NS(event_type="error", error=NS(message="boom"))], "boom"),
    ],
)
def test_stream_reports_failures(api, events, expected):
    api.events = events
    with pytest.raises(GeminiError, match=expected):
        list(run_stream())


@pytest.mark.parametrize(
    "status, detail, expected",
    [(400, "API_KEY_INVALID", "APIキーが無効"), (429, "", "利用上限"), (503, "", "一時的な障害")],
)
def test_http_errors_are_translated(api, status, detail, expected):
    exc = Exception(detail)
    exc.status_code = status
    api.events = exc
    with pytest.raises(GeminiError, match=expected):
        list(run_stream())


# --- 画面 ---


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t.id)
def test_every_tool_generates(api, tool):
    at = AppTest.from_file(APP).run()
    at.sidebar.radio(key="tool_id").set_value(tool.id).run()
    for field in tool.fields:
        if field.required:
            widgets = at.text_area if field.kind == "textarea" else at.text_input
            widgets(key=f"input_{tool.id}_{field.key}").input("入力テスト")
    click(at, "✨ 生成する")
    assert not at.exception
    assert at.code[0].value == "件名: テスト\n本文 $100"
    assert "入力テスト" in api.calls[0]["input"]


def test_required_field_is_checked(api):
    at = click(AppTest.from_file(APP).run(), "✨ 生成する")
    assert "テーマ" in at.error[0].value
    assert api.calls == []


def test_missing_api_key_is_reported(api, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "your_api_key_here")
    at = AppTest.from_file(APP).run()
    at.text_input(key="input_blog_topic").input("猫")
    click(at, "✨ 生成する")
    assert "APIキーを設定" in at.error[0].value
    assert api.calls == []


def test_switch_refine_fail_and_restore(api):
    at = AppTest.from_file(APP).run()
    at.text_input(key="input_blog_topic").input("猫")
    click(at, "✨ 生成する")

    # ツールを切り替えて戻っても、入力と結果が残る
    at.sidebar.radio(key="tool_id").set_value("summary").run()
    assert not at.code
    at.sidebar.radio(key="tool_id").set_value("blog").run()
    assert at.text_input(key="input_blog_topic").value == "猫"
    assert at.code[0].value.startswith("件名")

    # 修正依頼には、元の入力と現在の成果物が含まれる
    def refine():
        next(t for t in at.text_input if t.label == "この結果を修正する").input("短く")
        click(at, "🔁 修正する")

    api.events = [delta("修正版"), completed()]
    refine()
    assert at.code[0].value == "修正版"
    sent = api.calls[-1]["input"]
    assert "猫" in sent and "本文 $100" in sent and "短く" in sent

    # 修正が失敗しても、直前の結果は残る
    exc = Exception()
    exc.status_code = 429
    api.events = exc
    refine()
    assert "利用上限" in at.error[0].value
    assert at.code[0].value == "修正版"

    # 履歴から最初の結果に戻せる
    at.button(key="history_1").click().run()
    assert not at.exception
    assert at.code[0].value.startswith("件名")
