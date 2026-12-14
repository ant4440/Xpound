import asyncio
import os
import threading
import time

import flet as ft
import httpx

BASE_URL = os.environ.get("AI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai").rstrip("/")
MODEL = os.environ.get("AI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
API_KEY = os.environ.get("AI_API_KEY", "").strip()


def format_elapsed(seconds: float) -> str:
    total = max(0, int(seconds))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


def send_message(message: str, client: httpx.Client) -> str:
    if not API_KEY:
        return "No `AI_API_KEY` is set. Add it to your environment before starting the app."

    response = client.post(
        f"{BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {API_KEY}"},
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": message}],
            "temperature": 0.7,
        },
        timeout=60.0,
    )
    response.raise_for_status()
    data = response.json()
    return (data["choices"][0]["message"]["content"] or "").strip() or "_Empty response._"


def main(page: ft.Page) -> None:
    page.title = "AI Test"
    page.bgcolor = "#F6F7F9"
    page.padding = 0
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(font_family="Segoe UI")

    messages = ft.ListView(expand=True, spacing=14, padding=ft.Padding.symmetric(horizontal=24, vertical=20), auto_scroll=True)

    prompt = ft.TextField(
        hint_text="Message the AI...",
        hint_style=ft.TextStyle(color="#9CA3AF"),
        multiline=True,
        min_lines=1,
        max_lines=6,
        shift_enter=True,
        border_color="#D7DBE2",
        focused_border_color="#111827",
        border_radius=14,
        bgcolor="#FFFFFF",
        content_padding=ft.Padding.symmetric(horizontal=16, vertical=14),
        expand=True,
        text_style=ft.TextStyle(size=14, color="#111827"),
    )

    typing_dots = ft.Text("●", size=13, color="#6B7280", weight=ft.FontWeight.W_700)
    elapsed_text = ft.Text("0:00", size=12, color="#6B7280")
    stop_btn = ft.TextButton(
        "Stop",
        icon=ft.Icons.STOP_CIRCLE_OUTLINED,
        style=ft.ButtonStyle(color="#B91C1C"),
    )

    typing_row = ft.Row(
        [
            ft.Container(
                content=ft.Row(
                    [
                        typing_dots,
                        ft.Text("Thinking", size=13, color="#6B7280"),
                        ft.Container(
                            content=elapsed_text,
                            padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                            bgcolor="#F3F4F6",
                            border_radius=8,
                        ),
                        stop_btn,
                    ],
                    spacing=10,
                    tight=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                bgcolor="#FFFFFF",
                border=ft.Border.all(1, "#E5E7EB"),
                border_radius=16,
                padding=ft.Padding.symmetric(horizontal=14, vertical=8),
            )
        ],
        alignment=ft.MainAxisAlignment.START,
        visible=False,
    )

    state = {"busy": False, "cancelled": False, "client": None, "started_at": 0.0}

    def ui_update() -> None:
        try:
            page.update()
        except Exception:
            pass

    def run_on_ui(fn) -> None:
        async def _apply() -> None:
            fn()
            ui_update()

        try:
            page.run_task(_apply)
            return
        except Exception:
            pass
        try:
            fn()
            ui_update()
        except Exception:
            pass

    def make_message(role: str, text: str) -> ft.Control:
        is_user = role == "user"
        bubble_color = "#111827" if is_user else "#FFFFFF"
        border = None if is_user else ft.Border.all(1, "#E5E7EB")
        content = (
            ft.Text(text, color="#FFFFFF", size=14, selectable=True)
            if is_user
            else ft.Markdown(text, selectable=True, extension_set=ft.MarkdownExtensionSet.GITHUB_WEB)
        )
        return ft.Row(
            [
                ft.Container(
                    content=content,
                    bgcolor=bubble_color,
                    border=border,
                    border_radius=16,
                    padding=ft.Padding.symmetric(horizontal=16, vertical=12),
                    width=760,
                    shadow=ft.BoxShadow(blur_radius=12, spread_radius=-6, color="#1A000000", offset=ft.Offset(0, 4)),
                )
            ],
            alignment=ft.MainAxisAlignment.END if is_user else ft.MainAxisAlignment.START,
        )

    def add_message(role: str, text: str) -> None:
        messages.controls.append(make_message(role, text))
        ui_update()

    def set_busy(busy: bool) -> None:
        state["busy"] = busy
        send_btn.disabled = busy
        prompt.disabled = busy
        typing_row.visible = busy
        if not busy:
            elapsed_text.value = "0:00"
            typing_dots.value = "●"
        ui_update()

    def stop_thinking(_: ft.ControlEvent = None) -> None:
        if not state["busy"]:
            return
        state["cancelled"] = True
        client = state.get("client")
        state["client"] = None
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
        set_busy(False)
        add_message("assistant", "_Stopped._")

    stop_btn.on_click = stop_thinking

    async def animate_typing() -> None:
        frames = ["●", "● ●", "● ● ●"]
        i = 0
        while state["busy"] and not state["cancelled"]:
            typing_dots.value = frames[i % len(frames)]
            elapsed_text.value = format_elapsed(time.time() - state["started_at"])
            ui_update()
            i += 1
            await asyncio.sleep(0.35)

    def do_send(_: ft.ControlEvent = None) -> None:
        text = (prompt.value or "").strip()
        if not text or state["busy"]:
            return

        prompt.value = ""
        add_message("user", text)

        state["cancelled"] = False
        state["started_at"] = time.time()
        state["client"] = httpx.Client()
        set_busy(True)
        page.run_task(animate_typing)

        def work() -> None:
            client = state["client"]
            try:
                reply = send_message(text, client)
                error = None
            except Exception as exc:
                reply = None
                error = exc
            finally:
                try:
                    if client is not None:
                        client.close()
                except Exception:
                    pass

            def apply() -> None:
                if state["cancelled"]:
                    return
                set_busy(False)
                if error is not None:
                    if isinstance(error, httpx.HTTPStatusError):
                        add_message(
                            "assistant",
                            f"**Request failed** (HTTP {error.response.status_code}).\n\n{error.response.text[:500]}",
                        )
                    else:
                        add_message("assistant", f"**Error:** {error}")
                else:
                    add_message("assistant", reply or "_Empty response._")

            run_on_ui(apply)

        threading.Thread(target=work, daemon=True).start()

    prompt.on_submit = do_send
    send_btn = ft.Button(
        content=ft.Text("Send", weight=ft.FontWeight.W_600),
        bgcolor="#111827",
        color="#FFFFFF",
        height=44,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12)),
        on_click=do_send,
    )

    clear_btn = ft.IconButton(
        icon=ft.Icons.DELETE_OUTLINE,
        icon_color="#6B7280",
        tooltip="Clear chat",
        on_click=lambda _: (messages.controls.clear(), ui_update()) if not state["busy"] else None,
    )

    header = ft.Container(
        bgcolor="#FFFFFF",
        border=ft.Border.only(bottom=ft.BorderSide(1, "#E5E7EB")),
        padding=ft.Padding.symmetric(horizontal=24, vertical=16),
        content=ft.Row(
            [
                ft.Column(
                    [
                        ft.Text("AI Test", size=20, weight=ft.FontWeight.W_700, color="#111827"),
                        ft.Text(f"Model: {MODEL}", size=12, color="#6B7280"),
                    ],
                    spacing=2,
                    tight=True,
                ),
                clear_btn,
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    composer = ft.Container(
        bgcolor="#F6F7F9",
        border=ft.Border.only(top=ft.BorderSide(1, "#E5E7EB")),
        padding=ft.Padding.symmetric(horizontal=24, vertical=16),
        content=ft.Column(
            [
                typing_row,
                ft.Row([prompt, send_btn], spacing=12, vertical_alignment=ft.CrossAxisAlignment.END),
            ],
            spacing=10,
            tight=True,
        ),
    )

    page.add(
        ft.Column(
            [header, ft.Container(content=messages, expand=True), composer],
            expand=True,
            spacing=0,
        )
    )


if __name__ == "__main__":
    ft.run(main)
