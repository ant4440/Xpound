import asyncio
import base64
import json
import mimetypes
import os
import threading
import time
from datetime import datetime
from pathlib import Path

import flet as ft
import httpx

from app.services.reference_books import search_reference_books


def load_env_file(path: Path) -> None:
    """Read KEY=VALUE lines from a local .env file. Existing env vars win."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_env_file(Path(__file__).resolve().parents[2] / ".env")

BASE_URL = os.environ.get("AI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai").rstrip("/")
MODEL = os.environ.get("AI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
API_KEY = os.environ.get("AI_API_KEY", "").strip()


def api_keys() -> list[str]:
    """Keys to try in order: AI_API_KEYS first, then AI_API_KEY."""
    keys: list[str] = []
    for raw in os.environ.get("AI_API_KEYS", "").split(","):
        key = raw.strip()
        if key and key not in keys:
            keys.append(key)
    single = os.environ.get("AI_API_KEY", "").strip()
    if single and single not in keys:
        keys.append(single)
    return keys

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
IMAGE_MIME_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_TEXT_CHARS = 20000
MAX_TOOL_ROUNDS = 5
GOOGLE_SEARCH_URL = "https://www.googleapis.com/customsearch/v1"

BG = "#F7F8FA"
SURFACE = "#FFFFFF"
SIDEBAR_BG = "#F7F8FA"
BORDER = "#E8EAEE"
BORDER_STRONG = "#D9DDE4"
FIELD_BG = "#F9FAFB"
TEXT = "#111827"
TEXT_MUTED = "#6B7280"
TEXT_FAINT = "#9CA3AF"
ACCENT = "#4F46E5"
ACCENT_SOFT = "#EEF2FF"
DANGER = "#DC2626"
SYSTEM_PROMPT = (
    "You are a helpful assistant in a chat app. "
    "Reply in GitHub-flavored Markdown. "
    "Use Markdown tables when you compare items or show structured data. "
    "Use bullet or numbered lists when you list points or steps. "
    "Use short headings and fenced code blocks where they help. "
    "Always put a blank line before and after a table or a list so it renders correctly. "
    "Use the web_search tool when the user asks about recent events or facts that may have changed, "
    "and cite the links you used. "
    "You can also use search_reference_books to search the local reference books in the backend. "
    "Use it only when the user asks about a book, an author, or a topic where a book's lessons or passages would help. "
    "Do not use it for unrelated requests. When you refer to a passage, name the book and section, and never invent quotes."
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "Get the current local date and time on the user's computer.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web with Google and return the top results (title, link, snippet).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "How many results to return, from 1 to 10. Default 5.",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_reference_books",
            "description": "Search the local reference books in the backend and return the best matching passages with book and section names. Use only when a book or its ideas are relevant.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The topic, concept, person, or phrase to look up in the reference books.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "How many passages to return, from 1 to 8. Default 4.",
                    },
                },
                "required": ["query"],
            },
        },
    },
]


def google_search(query: str, limit: int = 5) -> list[dict]:
    """Search Google with the Custom Search JSON API."""
    api_key = os.environ.get("GOOGLE_API_KEY", "").strip()
    cse_id = os.environ.get("GOOGLE_CSE_ID", "").strip()
    if not api_key or not cse_id:
        raise ValueError("Set GOOGLE_API_KEY and GOOGLE_CSE_ID to use web search.")
    num = max(1, min(int(limit), 10))
    response = httpx.get(
        GOOGLE_SEARCH_URL,
        params={"key": api_key, "cx": cse_id, "q": query, "num": num},
        timeout=15.0,
    )
    response.raise_for_status()
    data = response.json()
    return [
        {
            "title": item.get("title", ""),
            "link": item.get("link", ""),
            "snippet": item.get("snippet", ""),
        }
        for item in data.get("items", [])
    ]


def execute_tool(name: str, arguments: dict) -> str:
    """Run a local tool and return its result as a JSON string."""
    if name == "get_current_time":
        now = datetime.now().astimezone()
        return json.dumps(
            {
                "date": now.strftime("%Y-%m-%d"),
                "time": now.strftime("%H:%M:%S"),
                "weekday": now.strftime("%A"),
                "timezone": now.tzname() or "local",
                "iso": now.isoformat(timespec="seconds"),
            }
        )
    if name == "web_search":
        query = str(arguments.get("query") or "").strip()
        if not query:
            return json.dumps({"error": "Missing search query."})
        try:
            limit = int(arguments.get("limit", 5))
        except (TypeError, ValueError):
            limit = 5
        try:
            results = google_search(query, limit)
        except httpx.HTTPStatusError as exc:
            return json.dumps({"error": f"Google search failed (HTTP {exc.response.status_code})."})
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            return json.dumps({"error": f"Google search failed: {exc}"})
        return json.dumps({"results": results})
    if name == "search_reference_books":
        query = str(arguments.get("query") or "").strip()
        if not query:
            return json.dumps({"error": "Missing search query."})
        try:
            limit = int(arguments.get("limit", 4))
        except (TypeError, ValueError):
            limit = 4
        try:
            passages = search_reference_books(query, limit)
        except OSError as exc:
            return json.dumps({"error": f"Reference book search failed: {exc}"})
        return json.dumps({"results": [passage.as_dict() for passage in passages]})
    return json.dumps({"error": f"Unknown tool: {name}"})


def format_elapsed(seconds: float) -> str:
    total = max(0, int(seconds))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


def format_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def _make_image_attachment(name: str, size: int, data: bytes, mime_type: str = "") -> dict:
    if size > MAX_IMAGE_BYTES:
        raise ValueError(f"{name} is larger than {format_size(MAX_IMAGE_BYTES)}.")
    ext = os.path.splitext(name)[1].lower()
    mime = mime_type or mimetypes.guess_type(name)[0] or IMAGE_MIME_TYPES.get(ext, "") or "image/png"
    encoded = base64.b64encode(data).decode("ascii")
    return {"name": name, "size": size, "kind": "image", "content": f"data:{mime};base64,{encoded}"}


def _make_text_attachment(name: str, size: int, text: str) -> dict:
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS] + "\n...[truncated]"
    return {"name": name, "size": size, "kind": "text", "content": text}


def load_attachment(path: str, name: str) -> dict:
    """Read a file from disk and return an attachment dict, or raise ValueError."""
    ext = os.path.splitext(name)[1].lower()
    size = os.path.getsize(path)
    if ext in IMAGE_EXTENSIONS:
        with open(path, "rb") as handle:
            data = handle.read()
        return _make_image_attachment(name, size, data)
    try:
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read(MAX_TEXT_CHARS + 1)
    except (UnicodeDecodeError, OSError):
        raise ValueError(f"{name} is not a supported image or text file.")
    return _make_text_attachment(name, size, text)


def load_pasted_file(file: object) -> dict:
    """Turn a file pasted into the prompt field into an attachment dict, or raise ValueError."""
    data = file.bytes or b""
    name = (file.name or "").strip()
    mime_type = (getattr(file, "mime_type", "") or "").strip().lower()
    ext = os.path.splitext(name)[1].lower()
    is_image = ext in IMAGE_EXTENSIONS or mime_type in {"image/png", "image/jpeg", "image/gif", "image/webp"}
    if is_image:
        if not name:
            name = "pasted" + (IMAGE_MIME_TYPES.get(ext) or ".png")
        elif not ext:
            name += ".png"
        return _make_image_attachment(name, len(data), data, mime_type if mime_type.startswith("image/") else "")
    if not name:
        name = "pasted.txt"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{name} is not a supported image or text file.")
    return _make_text_attachment(name, len(data), text)


def image_base64(data_uri: str) -> str:
    """Return the base64 part of an image data URI or the input itself."""
    if data_uri.startswith("data:") and "," in data_uri:
        return data_uri.split(",", 1)[1]
    return data_uri


def normalize_markdown(text: str) -> str:
    """Add a blank line before a table when the model forgot it."""
    lines = text.splitlines()
    out: list[str] = []
    for index, line in enumerate(lines):
        if index > 0 and out and out[-1].strip() and "|" in line:
            next_line = lines[index + 1] if index + 1 < len(lines) else ""
            separator = next_line.replace("|", "").replace(":", "").replace("-", "").strip()
            if "|" in next_line and "-" in next_line and separator == "":
                out.append("")
        out.append(line)
    return "\n".join(out)


def build_content(message: str, attachments: list[dict]) -> str | list[dict]:
    text_parts = [message] if message else []
    image_parts: list[dict] = []
    for att in attachments:
        if att["kind"] == "image":
            image_parts.append({"type": "image_url", "image_url": {"url": att["content"]}})
        else:
            text_parts.append(f"[File: {att['name']}]\n{att['content']}")
    joined = "\n\n".join(text_parts)
    if not image_parts:
        return joined
    parts: list[dict] = []
    if joined:
        parts.append({"type": "text", "text": joined})
    parts.extend(image_parts)
    return parts


def send_message(
    message: str,
    client: httpx.Client,
    attachments: list[dict] | None = None,
    system_prompt: str = SYSTEM_PROMPT,
) -> str:
    keys = api_keys()
    if not keys:
        return "No `AI_API_KEY` is set. Add it to your environment before starting the app."

    content = build_content(message, attachments or [])
    chat_messages: list[dict] = [
        {"role": "system", "content": system_prompt or SYSTEM_PROMPT},
        {"role": "user", "content": content},
    ]
    for _ in range(MAX_TOOL_ROUNDS):
        payload = {
            "model": MODEL,
            "messages": chat_messages,
            "temperature": 0.7,
            "tools": TOOLS,
        }
        response = None
        for index, key in enumerate(keys):
            response = client.post(
                f"{BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json=payload,
                timeout=60.0,
            )
            if response.status_code in (401, 403, 429) and index < len(keys) - 1:
                continue
            response.raise_for_status()
            break
        assert response is not None
        data = response.json()
        reply = data["choices"][0]["message"]
        tool_calls = reply.get("tool_calls") or []
        if not tool_calls:
            return (reply.get("content") or "").strip() or "_Empty response._"
        chat_messages.append(
            {
                "role": "assistant",
                "content": reply.get("content") or "",
                "tool_calls": tool_calls,
            }
        )
        for call in tool_calls:
            function = call.get("function") or {}
            name = function.get("name") or ""
            raw_args = function.get("arguments") or "{}"
            try:
                arguments = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except (ValueError, TypeError):
                arguments = {}
            if not isinstance(arguments, dict):
                arguments = {}
            chat_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.get("id") or "",
                    "content": execute_tool(name, arguments),
                }
            )
    raise RuntimeError("The AI made too many tool calls.")


def main(page: ft.Page) -> None:
    page.title = "AI Test"
    page.bgcolor = BG
    page.padding = 0
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(font_family="Segoe UI")

    messages = ft.ListView(expand=True, spacing=16, padding=ft.Padding.symmetric(horizontal=32, vertical=28), auto_scroll=True)
    chats_list = ft.Column(spacing=2, expand=True, scroll=ft.ScrollMode.AUTO)

    prompt = ft.TextField(
        hint_text="Message the AI...",
        hint_style=ft.TextStyle(color=TEXT_FAINT, size=14),
        multiline=True,
        min_lines=1,
        max_lines=6,
        shift_enter=True,
        border=ft.InputBorder.NONE,
        bgcolor="#00000000",
        content_padding=ft.Padding.symmetric(horizontal=6, vertical=10),
        expand=True,
        text_style=ft.TextStyle(size=14, color=TEXT),
    )

    def make_dot() -> ft.Container:
        return ft.Container(width=6, height=6, border_radius=3, bgcolor=ACCENT)

    typing_dots = [make_dot() for _ in range(3)]
    elapsed_text = ft.Text("0:00", size=12, color=TEXT_MUTED)
    stop_btn = ft.TextButton(
        "Stop",
        icon=ft.Icons.STOP_CIRCLE_OUTLINED,
        style=ft.ButtonStyle(color=DANGER, text_style=ft.TextStyle(size=13)),
    )

    typing_row = ft.Row(
        [
            ft.Container(
                content=ft.Row(
                    [
                        ft.Row(
                            typing_dots,
                            spacing=5,
                            tight=True,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Container(
                            content=elapsed_text,
                            padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                            bgcolor=FIELD_BG,
                            border_radius=8,
                        ),
                        stop_btn,
                    ],
                    spacing=12,
                    tight=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                bgcolor=SURFACE,
                border=ft.Border.all(1, BORDER),
                border_radius=18,
                padding=ft.Padding.symmetric(horizontal=16, vertical=10),
            ),
        ],
        alignment=ft.MainAxisAlignment.START,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    attachments_row = ft.Row(spacing=8, wrap=True, visible=False)
    state = {
        "busy": False,
        "cancelled": False,
        "client": None,
        "started_at": 0.0,
        "attachments": [],
        "chats": [],
        "active_id": None,
        "next_id": 1,
        "name": "",
        "personalization": "",
        "view": "chat",
    }

    file_picker = ft.FilePicker()
    page.services.append(file_picker)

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

    def active_chat() -> dict:
        for chat in state["chats"]:
            if chat["id"] == state["active_id"]:
                return chat
        return state["chats"][0]

    def new_chat() -> dict:
        chat = {"id": state["next_id"], "title": "New chat", "messages": []}
        state["next_id"] += 1
        state["chats"].insert(0, chat)
        state["active_id"] = chat["id"]
        return chat

    def make_message(
        role: str,
        text: str,
        attachments: list[str] | None = None,
        images: list[str] | None = None,
    ) -> ft.Control:
        is_user = role == "user"
        if is_user:
            parts: list[ft.Control] = []
            if images:
                parts.append(
                    ft.Row(
                        [
                            ft.Image(
                                src=image_base64(data_uri),
                                width=200,
                                height=130,
                                fit=ft.BoxFit.COVER,
                                border_radius=12,
                            )
                            for data_uri in images
                        ],
                        spacing=8,
                        wrap=True,
                        run_spacing=8,
                    )
                )
            if attachments:
                parts.append(
                    ft.Text(
                        "Attached: " + ", ".join(attachments),
                        size=12,
                        color="#A5B4FC",
                    )
                )
            if text:
                parts.append(ft.Text(text, color=SURFACE, size=14, selectable=True))
            content = ft.Column(parts, spacing=6, tight=True)
            bubble = ft.Container(
                content=content,
                bgcolor=TEXT,
                border_radius=20,
                padding=ft.Padding.symmetric(horizontal=18, vertical=12),
                width=640,
            )
            return ft.Row([bubble], alignment=ft.MainAxisAlignment.END)
        content = ft.Markdown(
            normalize_markdown(text),
            selectable=True,
            extension_set=ft.MarkdownExtensionSet.GITHUB_WEB,
        )
        bubble = ft.Container(
            content=content,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            border_radius=20,
            padding=ft.Padding.symmetric(horizontal=18, vertical=14),
            width=760,
        )
        return ft.Row([bubble], alignment=ft.MainAxisAlignment.START)

    def render_messages() -> None:
        chat = active_chat()
        messages.controls = [
            make_message(
                item["role"],
                item["text"],
                item.get("attachments"),
                item.get("images"),
            )
            for item in chat["messages"]
        ]
        ui_update()

    def render_chats() -> None:
        rows: list[ft.Control] = []
        for chat in state["chats"]:
            is_active = chat["id"] == state["active_id"]
            title = ft.Text(
                chat["title"],
                size=13,
                color=TEXT if is_active else "#4B5563",
                weight=ft.FontWeight.W_600 if is_active else ft.FontWeight.NORMAL,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
                expand=True,
            )
            select_area = ft.Container(
                content=title,
                padding=ft.Padding.only(left=10, right=6, top=9, bottom=9),
                expand=True,
                on_click=lambda _, cid=chat["id"]: select_chat(cid),
                border_radius=10,
            )
            edit_btn = ft.IconButton(
                icon=ft.Icons.EDIT_OUTLINED,
                icon_size=15,
                icon_color=TEXT_FAINT,
                tooltip="Rename chat",
                width=26,
                height=28,
                padding=0,
                on_click=lambda _, cid=chat["id"]: ask_rename_chat(cid),
            )
            delete_btn = ft.IconButton(
                icon=ft.Icons.DELETE_OUTLINE,
                icon_size=16,
                icon_color=TEXT_FAINT,
                tooltip="Delete chat",
                width=26,
                height=28,
                padding=0,
                on_click=lambda _, cid=chat["id"]: ask_delete_chat(cid),
            )
            rows.append(
                ft.Container(
                    content=ft.Row(
                        [select_area, edit_btn, delete_btn],
                        spacing=0,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    bgcolor=ACCENT_SOFT if is_active else None,
                    border_radius=10,
                    padding=ft.Padding.only(left=2, right=4),
                )
            )
        chats_list.controls = rows
        ui_update()

    def select_chat(chat_id: int) -> None:
        if state["busy"] or chat_id == state["active_id"]:
            return
        if not any(chat["id"] == chat_id for chat in state["chats"]):
            return
        state["active_id"] = chat_id
        state["attachments"] = []
        refresh_attachments()
        render_chats()
        render_messages()

    def delete_chat(chat_id: int) -> None:
        if state["busy"]:
            return
        state["chats"] = [chat for chat in state["chats"] if chat["id"] != chat_id]
        if not state["chats"]:
            new_chat()
        elif state["active_id"] == chat_id:
            state["active_id"] = state["chats"][0]["id"]
        state["attachments"] = []
        refresh_attachments()
        render_chats()
        render_messages()

    def ask_delete_chat(chat_id: int) -> None:
        if state["busy"]:
            return
        chat = next((c for c in state["chats"] if c["id"] == chat_id), None)
        if chat is None:
            return

        def close_dialog(_: ft.ControlEvent = None) -> None:
            page.pop_dialog()

        def confirm_delete(_: ft.ControlEvent = None) -> None:
            page.pop_dialog()
            delete_chat(chat_id)

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                bgcolor=SURFACE,
                shape=ft.RoundedRectangleBorder(radius=16),
                title=ft.Text("Delete chat?", size=18, weight=ft.FontWeight.W_600, color=TEXT),
                content=ft.Text(
                    f'"{chat["title"]}" will be deleted. This cannot be undone.',
                    size=14,
                    color=TEXT_MUTED,
                ),
                actions=[
                    ft.TextButton(
                        "Cancel",
                        style=ft.ButtonStyle(color=TEXT_MUTED),
                        on_click=close_dialog,
                    ),
                    ft.TextButton(
                        "Delete",
                        style=ft.ButtonStyle(color=DANGER),
                        on_click=confirm_delete,
                    ),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    def ask_rename_chat(chat_id: int) -> None:
        if state["busy"]:
            return
        chat = next((c for c in state["chats"] if c["id"] == chat_id), None)
        if chat is None:
            return

        name_field = ft.TextField(
            value=chat["title"],
            hint_text="Chat name",
            autofocus=True,
            border_color=BORDER_STRONG,
            focused_border_color=ACCENT,
            border_radius=12,
            bgcolor=FIELD_BG,
            content_padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            text_style=ft.TextStyle(size=14, color=TEXT),
        )

        def close_dialog(_: ft.ControlEvent = None) -> None:
            page.pop_dialog()

        def save_name(_: ft.ControlEvent = None) -> None:
            name = (name_field.value or "").strip()
            page.pop_dialog()
            if not name:
                return
            chat["title"] = name[:60] + ("…" if len(name) > 60 else "")
            chat["renamed"] = True
            render_chats()

        name_field.on_submit = save_name
        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                bgcolor=SURFACE,
                shape=ft.RoundedRectangleBorder(radius=16),
                title=ft.Text("Rename chat", size=18, weight=ft.FontWeight.W_600, color=TEXT),
                content=ft.Container(content=name_field, width=340, padding=ft.Padding.only(top=6)),
                actions=[
                    ft.TextButton(
                        "Cancel",
                        style=ft.ButtonStyle(color=TEXT_MUTED),
                        on_click=close_dialog,
                    ),
                    ft.TextButton(
                        "Save",
                        style=ft.ButtonStyle(color=ACCENT, text_style=ft.TextStyle(weight=ft.FontWeight.W_600)),
                        on_click=save_name,
                    ),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    def start_new_chat() -> None:
        if state["busy"]:
            return
        new_chat()
        state["attachments"] = []
        refresh_attachments()
        render_chats()
        render_messages()

    def add_message(
        role: str,
        text: str,
        attachments: list[str] | None = None,
        chat_id: int | None = None,
        images: list[str] | None = None,
    ) -> None:
        if chat_id is None:
            chat = active_chat()
        else:
            chat = next((c for c in state["chats"] if c["id"] == chat_id), active_chat())
        chat["messages"].append(
            {"role": role, "text": text, "attachments": attachments, "images": images or []}
        )
        if role == "user" and chat["title"] == "New chat" and not chat.get("renamed"):
            base = (text or "").strip()
            if not base and attachments:
                base = attachments[0]
            if base:
                chat["title"] = base[:36] + ("…" if len(base) > 36 else "")
        render_chats()
        if chat["id"] == state["active_id"]:
            messages.controls.append(make_message(role, text, attachments, images))
            ui_update()

    def refresh_attachments() -> None:
        chips: list[ft.Control] = []
        for index, att in enumerate(state["attachments"]):
            chips.append(
                ft.Container(
                    content=ft.Row(
                                                [
                            ft.Image(
                                src=image_base64(att["content"]),
                                width=32,
                                height=32,
                                fit=ft.BoxFit.COVER,
                                border_radius=8,
                            )
                            if att["kind"] == "image"
                            else ft.Icon(ft.Icons.DESCRIPTION_OUTLINED, size=14, color=TEXT_MUTED),
                            ft.Text(f"{att['name']} ({format_size(att['size'])})", size=12, color=TEXT_MUTED),

                                    ft.IconButton(
                                        icon=ft.Icons.CLOSE,
                                        icon_size=14,
                                        icon_color=TEXT_FAINT,
                                        tooltip="Remove attachment",
                                        padding=0,
                                        width=22,
                                        height=22,
                                        on_click=lambda _, i=index: remove_attachment(i),
                                    ),
                                ],
                                spacing=4,
                                tight=True,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            bgcolor=SURFACE,
                            border=ft.Border.all(1, BORDER),
                            border_radius=12,
                            padding=ft.Padding.only(left=6, right=4, top=4, bottom=4),
                        )

            )
        attachments_row.controls = chips
        attachments_row.visible = bool(chips)
        ui_update()

    def remove_attachment(index: int) -> None:
        if state["busy"] or index >= len(state["attachments"]):
            return
        state["attachments"].pop(index)
        refresh_attachments()

    def add_pasted_files(files: list[object]) -> None:
        if state["busy"]:
            return
        errors: list[str] = []
        for file in files or []:
            try:
                attachment = load_pasted_file(file)
            except (ValueError, OSError) as exc:
                errors.append(str(exc))
                continue
            state["attachments"].append(attachment)
        refresh_attachments()
        for message in errors:
            add_message("assistant", f"**Error:** {message}")

    def handle_paste_files(event: ft.TextFieldPasteFilesEvent) -> None:
        add_pasted_files(event.files)

    async def pick_files(_: ft.ControlEvent = None) -> None:
        if state["busy"]:
            return
        try:
            picked = await file_picker.pick_files(allow_multiple=True)
        except Exception as exc:
            add_message("assistant", f"**Error:** {exc}")
            return
        errors: list[str] = []
        for file in picked or []:
            path = getattr(file, "path", None)
            if not path:
                errors.append(f"Could not read {file.name}.")
                continue
            try:
                attachment = load_attachment(path, file.name)
            except (ValueError, OSError) as exc:
                errors.append(str(exc))
                continue
            state["attachments"].append(attachment)
        refresh_attachments()
        for message in errors:
            add_message("assistant", f"**Error:** {message}")

    def set_busy(busy: bool) -> None:
        state["busy"] = busy
        send_btn.disabled = busy
        prompt.disabled = busy
        attach_btn.disabled = busy
        new_chat_btn.disabled = busy
        if busy:
            if typing_row not in messages.controls:
                messages.controls.append(typing_row)
        else:
            if typing_row in messages.controls:
                messages.controls.remove(typing_row)
            elapsed_text.value = "0:00"
            for dot in typing_dots:
                dot.width = 6
                dot.height = 6
                dot.border_radius = 3
                dot.opacity = 1.0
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
        i = 0
        while state["busy"] and not state["cancelled"]:
            active = i % len(typing_dots)
            for index, dot in enumerate(typing_dots):
                if index == active:
                    dot.width = 10
                    dot.height = 10
                    dot.border_radius = 5
                    dot.opacity = 1.0
                else:
                    dot.width = 6
                    dot.height = 6
                    dot.border_radius = 3
                    dot.opacity = 0.45
            elapsed_text.value = format_elapsed(time.time() - state["started_at"])
            ui_update()
            i += 1
            await asyncio.sleep(0.3)

    def do_send(_: ft.ControlEvent = None) -> None:
        if state["busy"]:
            return
        text = (prompt.value or "").strip()
        attachments = list(state["attachments"])
        if not text and not attachments:
            return

        chat_id = active_chat()["id"]
        prompt.value = ""
        state["attachments"] = []
        refresh_attachments()
        add_message(
            "user",
            text,
            [att["name"] for att in attachments] or None,
            chat_id=chat_id,
            images=[att["content"] for att in attachments if att["kind"] == "image"],
        )

        state["cancelled"] = False
        state["started_at"] = time.time()
        state["client"] = httpx.Client()
        set_busy(True)
        page.run_task(animate_typing)

        def work() -> None:
            client = state["client"]
            try:
                reply = send_message(text, client, attachments, build_system_prompt())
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
                            chat_id=chat_id,
                        )
                    else:
                        add_message("assistant", f"**Error:** {error}", chat_id=chat_id)
                else:
                    add_message("assistant", reply or "_Empty response._", chat_id=chat_id)

            run_on_ui(apply)

        threading.Thread(target=work, daemon=True).start()

    prompt.on_submit = do_send
    prompt.on_paste_files = handle_paste_files
    attach_btn = ft.IconButton(
        icon=ft.Icons.ATTACH_FILE,
        icon_size=20,
        icon_color=TEXT_MUTED,
        tooltip="Attach files",
        width=38,
        height=38,
        on_click=pick_files,
    )
    send_btn = ft.IconButton(
        icon=ft.Icons.ARROW_UPWARD,
        icon_size=18,
        icon_color=SURFACE,
        bgcolor=ACCENT,
        tooltip="Send",
        width=38,
        height=38,
        style=ft.ButtonStyle(shape=ft.CircleBorder(), padding=0),
        on_click=do_send,
    )

    def build_system_prompt() -> str:
        parts = [SYSTEM_PROMPT]
        name = state["name"].strip()
        if name:
            parts.append(f"The user's name is {name}.")
        personalization = state["personalization"].strip()
        if personalization:
            parts.append("User preferences for your replies:\n" + personalization)
        return "\n\n".join(parts)

    root = ft.Container(expand=True)

    def show_view(name: str) -> None:
        state["view"] = name
        root.content = build_settings_view() if name == "settings" else main_row
        ui_update()

    def build_settings_view() -> ft.Control:
        name_field = ft.TextField(
            label="Name",
            value=state["name"],
            hint_text="What should the AI call you?",
            border_color=BORDER_STRONG,
            focused_border_color=ACCENT,
            border_radius=12,
            bgcolor=FIELD_BG,
            label_style=ft.TextStyle(color=TEXT_MUTED, size=13),
            hint_style=ft.TextStyle(color=TEXT_FAINT, size=13),
            content_padding=ft.Padding.symmetric(horizontal=14, vertical=14),
            text_style=ft.TextStyle(size=14, color=TEXT),
        )
        personalization_field = ft.TextField(
            label="Personalization",
            value=state["personalization"],
            hint_text="Tell the AI how you want it to reply...",
            multiline=True,
            min_lines=3,
            max_lines=6,
            border_color=BORDER_STRONG,
            focused_border_color=ACCENT,
            border_radius=12,
            bgcolor=FIELD_BG,
            label_style=ft.TextStyle(color=TEXT_MUTED, size=13),
            hint_style=ft.TextStyle(color=TEXT_FAINT, size=13),
            content_padding=ft.Padding.symmetric(horizontal=14, vertical=14),
            text_style=ft.TextStyle(size=14, color=TEXT),
        )

        def save_settings(_: ft.ControlEvent = None) -> None:
            state["name"] = (name_field.value or "").strip()
            state["personalization"] = (personalization_field.value or "").strip()
            show_view("chat")

        settings_header = ft.Container(
            bgcolor=SURFACE,
            border=ft.Border.only(bottom=ft.BorderSide(1, BORDER)),
            padding=ft.Padding.symmetric(horizontal=18, vertical=14),
            content=ft.Row(
                [
                    ft.IconButton(
                        icon=ft.Icons.ARROW_BACK,
                        icon_color=TEXT_MUTED,
                        tooltip="Back to chat",
                        on_click=lambda _: show_view("chat"),
                    ),
                    ft.Column(
                        [
                            ft.Text("Settings", size=16, weight=ft.FontWeight.W_600, color=TEXT),
                            ft.Text("Name and personalization", size=12, color=TEXT_MUTED),
                        ],
                        spacing=1,
                        tight=True,
                    ),
                ],
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

        card = ft.Container(
            width=640,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            border_radius=18,
            padding=ft.Padding.all(28),
            content=ft.Column(
                [
                    ft.Text("Profile", size=13, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                    name_field,
                    personalization_field,
                    ft.Row(
                        [
                            ft.Button(
                                "Save",
                                bgcolor=ACCENT,
                                color=SURFACE,
                                height=40,
                                style=ft.ButtonStyle(
                                    shape=ft.RoundedRectangleBorder(radius=10),
                                    text_style=ft.TextStyle(size=14, weight=ft.FontWeight.W_600),
                                    padding=ft.Padding.symmetric(horizontal=20),
                                ),
                                on_click=save_settings,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.END,
                    ),
                ],
                spacing=16,
                tight=True,
            ),
        )

        return ft.Column(
            [
                settings_header,
                ft.Container(
                    content=card,
                    expand=True,
                    alignment=ft.Alignment.TOP_CENTER,
                    padding=ft.Padding.only(left=24, right=24, top=32, bottom=24),
                ),
            ],
            expand=True,
            spacing=0,
        )

    def open_settings(_: ft.ControlEvent = None) -> None:
        show_view("settings")

    header = ft.Container(
        bgcolor=SURFACE,
        border=ft.Border.only(bottom=ft.BorderSide(1, BORDER)),
        padding=ft.Padding.symmetric(horizontal=28, vertical=14),
        content=ft.Row(
            [
                ft.Text("AI Test", size=16, weight=ft.FontWeight.W_600, color=TEXT),
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Container(width=7, height=7, border_radius=4, bgcolor="#22C55E"),
                            ft.Text(MODEL, size=12, color=TEXT_MUTED),
                        ],
                        spacing=6,
                        tight=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    bgcolor=FIELD_BG,
                    border=ft.Border.all(1, BORDER),
                    border_radius=999,
                    padding=ft.Padding.symmetric(horizontal=10, vertical=5),
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    settings_btn = ft.Container(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.SETTINGS_OUTLINED, size=18, color=TEXT_MUTED),
                ft.Text("Settings", size=13, color="#4B5563"),
            ],
            spacing=10,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(horizontal=10, vertical=10),
        border_radius=10,
        on_click=open_settings,
    )

    new_chat_btn = ft.TextButton(
        content=ft.Text("New chat", size=13, weight=ft.FontWeight.W_500),
        icon=ft.Icons.ADD,
        style=ft.ButtonStyle(
            color=TEXT,
            bgcolor=SURFACE,
            side=ft.BorderSide(1, BORDER),
            shape=ft.RoundedRectangleBorder(radius=10),
            padding=ft.Padding.symmetric(horizontal=10, vertical=8),
            icon_size=16,
        ),
        on_click=lambda _: start_new_chat(),
    )

    sidebar = ft.Container(
        width=264,
        bgcolor=SIDEBAR_BG,
        border=ft.Border.only(right=ft.BorderSide(1, BORDER)),
        padding=ft.Padding.symmetric(horizontal=12, vertical=14),
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(
                            "Chats",
                            size=11,
                            weight=ft.FontWeight.W_700,
                            color=TEXT_MUTED,
                            max_lines=1,
                        ),
                        ft.Container(expand=True),
                        new_chat_btn,
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                ),
                ft.Container(content=chats_list, expand=True, padding=ft.Padding.only(top=4)),
                ft.Container(
                    content=settings_btn,
                    border=ft.Border.only(top=ft.BorderSide(1, BORDER)),
                    padding=ft.Padding.only(top=8),
                ),
            ],
            spacing=8,
            expand=True,
        ),
    )

    composer_box = ft.Container(
        bgcolor=SURFACE,
        border=ft.Border.all(1, BORDER),
        border_radius=24,
        padding=ft.Padding.only(left=8, right=8, top=6, bottom=6),
        shadow=ft.BoxShadow(blur_radius=16, spread_radius=-8, color="#14000000", offset=ft.Offset(0, 4)),
        content=ft.Row(
            [attach_btn, prompt, send_btn],
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.END,
        ),
    )

    composer = ft.Container(
        bgcolor=SURFACE,
        padding=ft.Padding.only(left=24, right=24, top=12, bottom=18),
        content=ft.Row(
            [
                ft.Container(
                    content=ft.Column(
                        [attachments_row, composer_box],
                        spacing=10,
                        tight=True,
                    ),
                    width=760,
                )
            ],
            alignment=ft.MainAxisAlignment.CENTER,
        ),
    )

    new_chat()
    render_chats()

    main_row = ft.Row(
        [
            sidebar,
            ft.Column(
                [header, ft.Container(content=messages, expand=True, bgcolor=SURFACE), composer],
                expand=True,
                spacing=0,
            ),
        ],
        expand=True,
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.STRETCH,
    )

    root.content = main_row
    page.add(root)


if __name__ == "__main__":
    ft.run(main)
