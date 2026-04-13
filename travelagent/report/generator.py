"""Markdown (and optional PDF) report generator."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from rich.console import Console
from rich.markdown import Markdown

from travelagent.models.trip import TravelPlan

_TEMPLATES_DIR = Path(__file__).parent / "templates"
_TEMPLATE_NAME = "travel_report.md.j2"

console = Console()


class ReportGenerator:
    def __init__(self) -> None:
        self._env = Environment(
            loader=FileSystemLoader(str(_TEMPLATES_DIR)),
            autoescape=select_autoescape(disabled_extensions=("j2",)),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def render_markdown(self, plan: TravelPlan) -> str:
        """Render the travel plan as a Markdown string."""
        template = self._env.get_template(_TEMPLATE_NAME)
        return template.render(
            plan=plan,
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        )

    def save_markdown(self, plan: TravelPlan, output_path: Path | str) -> Path:
        """Render and save the Markdown report to disk."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        md_content = self.render_markdown(plan)
        output_path.write_text(md_content, encoding="utf-8")
        return output_path

    def display_in_terminal(self, plan: TravelPlan) -> None:
        """Render and display the report in the terminal using rich."""
        md_content = self.render_markdown(plan)
        console.print(Markdown(md_content))

    def save_pdf(self, plan: TravelPlan, output_path: Path | str) -> Path:
        """
        Render and save as PDF (requires 'weasyprint' extra).
        Install with: pip install travelagent[pdf]
        """
        try:
            from weasyprint import HTML
        except ImportError as e:
            raise ImportError(
                "PDF generation requires weasyprint. "
                "Install it with: pip install travelagent[pdf]"
            ) from e
        except OSError as e:
            raise OSError(
                "WeasyPrint is installed but its required system libraries are missing.\n"
                "On macOS, install them with Homebrew:\n\n"
                "    brew install pango\n\n"
                "Then retry. See https://doc.courtbouillon.org/weasyprint/stable/first_steps.html"
            ) from e

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        md_content = self.render_markdown(plan)
        # Convert Markdown to basic HTML for weasyprint
        html_content = _markdown_to_html(md_content)
        HTML(string=html_content).write_pdf(str(output_path))
        return output_path


def _markdown_to_html(md: str) -> str:
    """Minimal Markdown → HTML conversion for PDF generation."""
    try:
        import markdown as md_lib
        return f"<html><body>{md_lib.markdown(md, extensions=['tables'])}</body></html>"
    except ImportError:
        # Fallback: wrap raw markdown in a <pre> block
        escaped = md.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return f"<html><body><pre>{escaped}</pre></body></html>"
