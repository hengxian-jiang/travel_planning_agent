"""Email delivery stub — Phase 2 implementation placeholder."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console

console = Console()


class EmailSender:
    """
    Sends the travel report via email.

    Phase 1: stub — logs a message to the console.
    Phase 2: implement with SendGrid or Resend using SENDGRID_API_KEY from .env.
    """

    def send(
        self,
        recipient: str,
        subject: str,
        markdown_path: Path,
    ) -> bool:
        """
        Send the report to the given recipient.

        Returns True on success, False on failure.
        """
        # Phase 2 implementation: replace this block with real email logic.
        console.print(
            f"[yellow]Email delivery not yet implemented (Phase 2).[/yellow]\n"
            f"Would send '{markdown_path.name}' to {recipient}."
        )
        return False
