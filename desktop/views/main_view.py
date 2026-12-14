import flet as ft

ORANGE = "#FF6A00"
ORANGE_DEEP = "#E35A00"
ORANGE_SOFT = "#FFE9D8"
INK = "#17120E"
MUTED = "#7B6F66"
PAPER = "#FDF8F3"
CARD = "#FFFFFF"
LINE = "#ECD9C9"
PLACEHOLDER = "#B3A498"


class XpoundView:
    """Builds and updates the Flet UI. No business logic."""

    def __init__(self, page: ft.Page, *, max_length: int = 4000) -> None:
        self.page = page
        self.max_length = max_length
        self.on_generate = None
        self.on_summary_change = None
        self._build()

    @property
    def summary(self) -> str:
        return self.summary_field.value or ""

    def run_on_ui(self, fn) -> None:
        invoker = getattr(self.page, "invoke_later", None)
        if callable(invoker):
            try:
                invoker(fn)
                return
            except Exception:
                pass
        fn()
        try:
            self.page.update()
        except Exception:
            pass

    def set_input_state(self, *, char_count: int, max_length: int, can_generate: bool) -> None:
        self.counter.value = f"{char_count} / {max_length}"
        self.generate_btn.disabled = not can_generate
        self.page.update()

    def set_busy(self, busy: bool, *, can_generate: bool) -> None:
        self.summary_field.disabled = busy
        self.generate_btn.disabled = busy or not can_generate
        self.generate_btn.content = self._button_content("Working..." if busy else "Generate draft")
        self.page.update()

    def show_error(self, message: str) -> None:
        self.error_text.value = message
        self.error_box.visible = bool(message)
        self.page.update()

    def show_result(self, content: str) -> None:
        self.result_body.value = content
        self.result_body.color = INK
        self.result_body.italic = False
        self.page.update()

    def _build(self) -> None:
        page = self.page
        page.title = "Xpound"
        page.bgcolor = PAPER
        page.padding = 0
        page.scroll = ft.ScrollMode.AUTO
        page.theme_mode = ft.ThemeMode.LIGHT
        page.fonts = {
            "Archivo": "https://fonts.googleapis.com/css2?family=Archivo:ital,wght@0,400;0,500;0,600;0,700;0,800;1,600;1,700;1,800&display=swap",
            "DM Mono": "https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&display=swap",
        }
        page.theme = ft.Theme(font_family="Archivo")

        self.summary_field = ft.TextField(
            label="Your starting point",
            label_style=ft.TextStyle(size=12, weight=ft.FontWeight.W_700, color=INK),
            hint_text="A product, an idea, a moment worth sharing...",
            hint_style=ft.TextStyle(color=PLACEHOLDER, size=14),
            multiline=True,
            min_lines=7,
            max_lines=10,
            max_length=self.max_length,
            border_color=LINE,
            focused_border_color=ORANGE,
            border_radius=12,
            bgcolor="#FFFDFA",
            color=INK,
            cursor_color=ORANGE,
            content_padding=16,
            text_style=ft.TextStyle(size=14, height=1.65, color=INK),
            on_change=self._handle_summary_change,
        )

        self.counter = ft.Text(f"0 / {self.max_length}", size=10, color=MUTED, font_family="DM Mono")

        self.error_text = ft.Text("", size=12, color="#B23A12")
        self.error_box = ft.Container(
            visible=False,
            bgcolor="#FFF0E6",
            border=ft.Border.all(1, "#FFD3B8"),
            border_radius=11,
            padding=ft.Padding.symmetric(horizontal=13, vertical=11),
            content=self.error_text,
        )

        self.result_body = ft.Text(
            "Your next draft will take shape here.",
            size=16,
            color=PLACEHOLDER,
            italic=True,
            selectable=True,
            style=ft.TextStyle(height=1.7),
        )

        self.generate_btn = ft.Button(
            content=self._button_content("Generate draft"),
            style=ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: ORANGE,
                    ft.ControlState.HOVERED: ORANGE_DEEP,
                    ft.ControlState.DISABLED: "#F3B88F",
                },
                color={ft.ControlState.DEFAULT: "#FFFFFF", ft.ControlState.DISABLED: "#FFFFFF"},
                shape=ft.RoundedRectangleBorder(radius=11),
                padding=ft.Padding.symmetric(horizontal=18, vertical=14),
                elevation={"default": 0, "hovered": 1},
                animation_duration=150,
            ),
            disabled=True,
            on_click=self._handle_generate_click,
        )

        page.add(
            ft.Container(
                content=ft.Column([self._topbar(), self._workspace(), self._footer()], spacing=0, expand=True),
                padding=ft.Padding.symmetric(horizontal=60),
                expand=True,
                alignment=ft.alignment.top_center,
            )
        )

    def _button_content(self, label: str) -> ft.Row:
        return ft.Row(
            [ft.Text(label, weight=ft.FontWeight.W_700, size=13), ft.Text("→", size=13)],
            tight=True,
            spacing=8,
        )

    def _handle_summary_change(self, _: ft.ControlEvent) -> None:
        if self.on_summary_change:
            self.on_summary_change()

    def _handle_generate_click(self, _: ft.ControlEvent) -> None:
        if self.on_generate:
            self.on_generate()

    def _topbar(self) -> ft.Container:
        logo = ft.Container(
            width=34,
            height=34,
            border_radius=9,
            bgcolor=ORANGE,
            alignment=ft.Alignment.CENTER,
            shadow=ft.BoxShadow(blur_radius=16, spread_radius=-4, color="#D9FF6A00", offset=ft.Offset(0, 8)),
            content=ft.Text("XP", size=15, weight=ft.FontWeight.W_800, italic=True, color="#FFFFFF"),
        )
        brand = ft.Row(
            [
                logo,
                ft.Row(
                    [
                        ft.Text("xpound", size=22, weight=ft.FontWeight.W_800, italic=True, color=INK),
                        ft.Text(".", size=22, weight=ft.FontWeight.W_800, italic=True, color=ORANGE),
                    ],
                    spacing=0,
                    tight=True,
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        status = ft.Row(
            [
                ft.Container(
                    width=7,
                    height=7,
                    border_radius=4,
                    bgcolor=ORANGE,
                    shadow=ft.BoxShadow(blur_radius=0, spread_radius=3, color=ORANGE_SOFT),
                ),
                ft.Text("WORKSPACE", size=10, color=MUTED, font_family="DM Mono"),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        return ft.Container(
            content=ft.Row([brand, status], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            padding=ft.Padding.symmetric(vertical=24),
            border=ft.Border.only(bottom=ft.BorderSide(1, LINE)),
        )

    def _workspace(self) -> ft.Container:
        intro = ft.Column(
            [
                ft.Text("IDEAS, IN GOOD FORM", size=10, color=ORANGE_DEEP, font_family="DM Mono"),
                ft.Container(height=10),
                ft.Text(
                    spans=[
                        ft.TextSpan("Give the thought\n"),
                        ft.TextSpan("some "),
                        ft.TextSpan("room.", style=ft.TextStyle(color=ORANGE, italic=True)),
                    ],
                    size=56,
                    weight=ft.FontWeight.W_800,
                    italic=True,
                    color=INK,
                    style=ft.TextStyle(height=0.96),
                ),
                ft.Container(height=18),
                ft.Text(
                    "Start with the rough version. Shape it into something ready to share.",
                    size=14,
                    color=MUTED,
                    style=ft.TextStyle(height=1.7),
                    width=280,
                ),
            ],
            spacing=0,
            tight=True,
        )

        input_card = ft.Container(
            bgcolor=CARD,
            border=ft.Border.all(1, LINE),
            border_radius=18,
            padding=22,
            shadow=ft.BoxShadow(blur_radius=50, spread_radius=-20, color="#2A3C1E0A", offset=ft.Offset(0, 24)),
            content=ft.Column(
                [
                    ft.Text("YOUR STARTING POINT", size=12, weight=ft.FontWeight.W_700, color=INK),
                    self.summary_field,
                    ft.Row(
                        [self.counter, self.generate_btn],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=12,
                tight=True,
            ),
        )

        result_card = ft.Container(
            bgcolor=CARD,
            border=ft.Border.all(1, LINE),
            border_radius=18,
            padding=22,
            shadow=ft.BoxShadow(blur_radius=50, spread_radius=-24, color="#223C1E0A", offset=ft.Offset(0, 24)),
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(width=14, height=2, border_radius=2, bgcolor=ORANGE),
                            ft.Text("YOUR DRAFT", size=10, color=ORANGE_DEEP, font_family="DM Mono"),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    self.result_body,
                ],
                spacing=14,
                tight=True,
            ),
        )

        return ft.Container(
            padding=ft.Padding.symmetric(vertical=50),
            content=ft.ResponsiveRow(
                [
                    ft.Container(intro, col={"xs": 12, "md": 5}, padding=ft.Padding.only(right=20, top=10)),
                    ft.Container(
                        ft.Column([input_card, result_card, self.error_box], spacing=18, expand=True),
                        col={"xs": 12, "md": 7},
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.START,
                run_spacing=30,
            ),
            expand=True,
        )

    def _footer(self) -> ft.Container:
        return ft.Container(
            content=ft.Row(
                [
                    ft.Text("XP / 001", size=10, color=MUTED, font_family="DM Mono"),
                    ft.Text("MAKE SOMETHING OF IT", size=10, color=MUTED, font_family="DM Mono"),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            padding=ft.Padding.symmetric(vertical=20),
            border=ft.Border.only(top=ft.BorderSide(1, LINE)),
        )
