import threading

from models import AIServiceError, DraftModel
from views import XpoundView


class XpoundController:
    """Coordinates user actions between the view and the model."""

    def __init__(self, model: DraftModel, view: XpoundView) -> None:
        self.model = model
        self.view = view
        self.view.on_generate = self.generate
        self.view.on_summary_change = self.handle_summary_change
        self.handle_summary_change()

    def handle_summary_change(self) -> None:
        summary = self.view.summary
        self.view.set_input_state(
            char_count=len(summary),
            max_length=self.model.MAX_LENGTH,
            can_generate=self.model.can_generate(summary),
        )

    def generate(self) -> None:
        summary = self.view.summary
        if not self.model.can_generate(summary):
            return

        self.view.show_error("")
        self.view.set_busy(True, can_generate=False)

        def work() -> None:
            try:
                content = self.model.generate(summary)
                error = ""
            except AIServiceError:
                content = None
                error = "The draft service is unavailable. Please try again."
            except Exception:
                content = None
                error = "Unable to generate a draft."

            def apply() -> None:
                can_generate = self.model.can_generate(self.view.summary)
                self.view.set_busy(False, can_generate=can_generate)
                if error:
                    self.view.show_error(error)
                elif content is not None:
                    self.view.show_result(content)

            self.view.run_on_ui(apply)

        threading.Thread(target=work, daemon=True).start()
