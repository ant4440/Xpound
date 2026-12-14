from app.services.ai import AIServiceError, create_draft


class DraftModel:
    """Application data and draft-generation rules. No UI dependencies."""

    MAX_LENGTH = 4000

    def normalize(self, summary: str) -> str:
        return (summary or "").strip()

    def can_generate(self, summary: str) -> bool:
        return bool(self.normalize(summary))

    def generate(self, summary: str) -> str:
        summary = self.normalize(summary)
        if not summary:
            raise ValueError("Summary must not be blank")
        return create_draft(summary)
