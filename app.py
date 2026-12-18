"""AIライティングツールの画面。起動: streamlit run app.py"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from gemini_client import MODELS, THINKING_LEVELS, GeminiError, stream_text
from writing_tools import TOOLS, Tool

HISTORY_LIMIT = 20
PLACEHOLDER_KEY = "your_api_key_here"
TOOLS_BY_ID = {tool.id: tool for tool in TOOLS}


def widget_key(tool: Tool, field_key: str) -> str:
    return f"input_{tool.id}_{field_key}"


def to_preview(text: str) -> str:
    """メールなどの改行を保ち、金額の $ が数式として表示されるのを防ぐ。"""
    return text.replace("$", "\\$").replace("\n", "  \n")


def init_state() -> None:
    st.session_state.setdefault("results", {})  # tool.id -> {"text", "prompt", "error"}
    st.session_state.setdefault("history", [])  # 新しい順
    # Streamlitは表示していない入力欄の値を破棄するので、書き戻してツール切替後も残す。
    for tool in TOOLS:
        for field in tool.fields:
            key = widget_key(tool, field.key)
            if key in st.session_state:
                st.session_state[key] = st.session_state[key]


def restore_history(entry: dict) -> None:
    st.session_state.tool_id = entry["tool_id"]
    st.session_state.results[entry["tool_id"]] = {
        "text": entry["text"],
        "prompt": entry["prompt"],
        "error": None,
    }


def render_sidebar() -> tuple[Tool, dict[str, str]]:
    with st.sidebar:
        st.title("✍️ AIライティング")
        tool_id = st.radio(
            "ツール",
            list(TOOLS_BY_ID),
            format_func=lambda i: f"{TOOLS_BY_ID[i].icon} {TOOLS_BY_ID[i].name}",
            key="tool_id",
            width="stretch",
        )

        st.divider()
        env_key = os.getenv("GEMINI_API_KEY", "").strip()
        if env_key == PLACEHOLDER_KEY:
            env_key = ""
        with st.expander("⚙️ 設定", expanded=not env_key):
            model = st.selectbox("モデル", list(MODELS), key="model")
            thinking = st.select_slider(
                "考える深さ", list(THINKING_LEVELS), value="バランス", key="thinking"
            )
            typed_key = st.text_input(
                "Gemini APIキー",
                type="password",
                key="api_key",
                placeholder=".env のキーを使用中" if env_key else "キーを入力",
                help="入力したキーは保存されません。毎回の入力を省くには .env に書いてください。",
            )
            st.caption("無料枠では、入力内容がGoogleのサービス改善に使われることがあります。")

        if st.session_state.history:
            with st.expander("🕘 履歴（ブラウザを閉じると消えます）"):
                for i, entry in enumerate(st.session_state.history):
                    tool = TOOLS_BY_ID[entry["tool_id"]]
                    snippet = " ".join(entry["text"].split())[:18]
                    st.button(
                        f"{tool.icon} {entry['time']} {snippet}…",
                        key=f"history_{i}",
                        on_click=restore_history,
                        args=(entry,),
                        width="stretch",
                    )

    settings = {
        "api_key": typed_key.strip() or env_key,
        "model": MODELS[model],
        "thinking_level": THINKING_LEVELS[thinking],
    }
    return TOOLS_BY_ID[tool_id], settings


def render_form(tool: Tool) -> dict[str, str] | None:
    """入力フォームを表示し、送信されたときだけ入力値を返す。"""
    values: dict[str, str] = {}
    with st.form(f"form_{tool.id}"):
        for field in tool.fields:
            label = f"{field.label} *" if field.required else field.label
            key = widget_key(tool, field.key)
            if field.kind == "textarea":
                value = st.text_area(label, key=key, height=field.height, placeholder=field.placeholder)
            elif field.kind == "select":
                value = st.selectbox(label, field.options, key=key)
            else:
                value = st.text_input(label, key=key, placeholder=field.placeholder)
            values[field.key] = value or ""
        submitted = st.form_submit_button("✨ 生成する", type="primary", width="stretch")
    return values if submitted else None


def generate(tool: Tool, settings: dict[str, str], prompt: str, base_prompt: str) -> None:
    """生成して結果と履歴に保存する。base_prompt は後の修正依頼で使う元の入力。"""
    if not settings["api_key"]:
        st.error("Gemini APIキーを設定してください（左の「設定」、または .env ファイル）。")
        return

    text, error = "", None
    area = st.empty()
    try:
        with st.spinner("生成中..."):
            for chunk in stream_text(
                system_instruction=tool.system_instruction, prompt=prompt, **settings
            ):
                text += chunk
                area.markdown(to_preview(text))
    except GeminiError as exc:
        error = str(exc)
    area.empty()

    if not text:
        # 修正に失敗しても、前の結果は消さない。
        st.error(error)
        return

    st.session_state.results[tool.id] = {"text": text, "prompt": base_prompt, "error": error}
    entry = {
        "tool_id": tool.id,
        "time": datetime.now().strftime("%H:%M"),
        "text": text,
        "prompt": base_prompt,
    }
    st.session_state.history = [entry, *st.session_state.history][:HISTORY_LIMIT]
    st.rerun()


def render_result(tool: Tool, settings: dict[str, str]) -> None:
    result = st.session_state.results.get(tool.id)
    if not result:
        return

    text = result["text"]
    st.subheader("生成結果")
    if result["error"]:
        st.warning(result["error"])

    preview, raw = st.tabs(["プレビュー", "コピー用テキスト"])
    with preview:
        st.markdown(to_preview(text))
    with raw:
        st.caption("右上のアイコンで全文をコピーできます。")
        st.code(text, language=None, wrap_lines=True)

    left, right = st.columns([3, 1], vertical_alignment="center")
    left.caption(f"{len(''.join(text.split())):,}文字（空白・改行を除く）")
    right.download_button(
        "💾 保存",
        text,
        file_name=f"{tool.id}_{datetime.now():%Y%m%d_%H%M%S}.md",
        mime="text/markdown",
        on_click="ignore",
        width="stretch",
    )

    with st.form(f"refine_{tool.id}", clear_on_submit=True):
        request = st.text_input("この結果を修正する", placeholder="例: もう少し短く、やわらかい言い方に")
        refine = st.form_submit_button("🔁 修正する")
    if refine and request.strip():
        prompt = (
            f"{result['prompt']}\n\n<現在の成果物>\n{text}\n</現在の成果物>\n\n"
            f"<修正依頼>\n{request.strip()}\n</修正依頼>\n\n"
            "現在の成果物に修正依頼を反映し、成果物の全文を出力してください。"
            "依頼と関係のない部分は変えないでください。"
        )
        generate(tool, settings, prompt, base_prompt=result["prompt"])


def main() -> None:
    load_dotenv(Path(__file__).with_name(".env"))
    st.set_page_config(page_title="AIライティングツール", page_icon="✍️")
    st.html(Path(__file__).with_name("style.css"))
    init_state()

    tool, settings = render_sidebar()
    st.header(f"{tool.icon} {tool.name}")
    st.caption(tool.description)

    values = render_form(tool)
    if values is not None:
        missing = tool.missing_fields(values)
        if missing:
            st.error(f"入力してください: {'、'.join(missing)}")
        else:
            prompt = tool.build_prompt(values)
            generate(tool, settings, prompt, base_prompt=prompt)

    render_result(tool, settings)


main()
