"""CLI entry point for TravelAgent AI."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import click
from rich.console import Console
from rich.prompt import Prompt
from rich.spinner import Spinner
from rich import print as rprint

from travelagent.config import config
from travelagent.models.trip import TripRequest

console = Console()


def _validate_date(value: str) -> str:
    try:
        date.fromisoformat(value)
        return value
    except ValueError:
        raise click.BadParameter(f"Date must be YYYY-MM-DD, got '{value}'.")


@click.group()
def cli() -> None:
    """TravelAgent AI — plan your perfect trip with one command."""


@cli.command()
@click.option("--origin", "-o", default=None, help="Departure city.")
@click.option("--destination", "-d", default=None, help="Destination city.")
@click.option("--days", "-n", default=None, type=int, help="Number of travel days.")
@click.option("--budget", "-b", default=None, type=float, help="Total budget.")
@click.option("--currency", "-c", default="USD", show_default=True, help="Currency code.")
@click.option("--departure", default=None, help="Departure date (YYYY-MM-DD).")
@click.option("--output", "-O", default=None, help="Output file path for the Markdown report.")
@click.option("--pdf", is_flag=True, default=False, help="Also generate a PDF report.")
@click.option("--email", default=None, help="Email address to send the report to (Phase 2).")
def plan(
    origin: str | None,
    destination: str | None,
    days: int | None,
    budget: float | None,
    currency: str,
    departure: str | None,
    output: str | None,
    pdf: bool,
    email: str | None,
) -> None:
    """Plan a complete trip from origin to destination."""
    # Validate config before proceeding
    try:
        config.validate()
    except ValueError as e:
        console.print(f"[red]Configuration error:[/red] {e}")
        console.print("Copy [bold].env.example[/bold] to [bold].env[/bold] and fill in your API keys.")
        sys.exit(1)

    # Interactive prompts for missing arguments
    if not origin:
        origin = Prompt.ask("Departure city")
    if not destination:
        destination = Prompt.ask("Destination city")
    if not days:
        days = int(Prompt.ask("Number of days", default="5"))
    if not budget:
        budget = float(Prompt.ask("Total budget", default="2000"))
    if not departure:
        default_departure = date.today().isoformat()
        departure = Prompt.ask("Departure date (YYYY-MM-DD)", default=default_departure)

    departure = _validate_date(departure)

    request = TripRequest(
        origin=origin,
        destination=destination,
        num_days=days,
        total_budget=budget,
        currency=currency.upper(),
        departure_date=departure,
    )

    console.rule("[bold blue]TravelAgent AI[/bold blue]")
    console.print(
        f"Planning {days}-day trip: [bold]{origin}[/bold] → [bold]{destination}[/bold] "
        f"| Budget: {currency} {budget:,.0f} | Departs: {departure}"
    )
    console.print()

    # Run the agent with progress indicators
    from travelagent.agent import TravelAgent

    agent = TravelAgent()

    with console.status("[bold green]Researching your trip...[/bold green]", spinner="dots"):
        travel_plan, _history = agent.plan(request)

    if travel_plan is None:
        console.print("[red]Could not produce a complete travel plan. Check the output above.[/red]")
        sys.exit(1)

    console.print("\n[bold green]Travel plan ready![/bold green]")

    # Generate report
    from travelagent.report.generator import ReportGenerator

    generator = ReportGenerator()
    generator.display_in_terminal(travel_plan)

    # Save Markdown
    if output is None:
        safe_dest = destination.lower().replace(" ", "_")
        output = f"travel_report_{safe_dest}_{departure}.md"

    md_path = Path(output)
    generator.save_markdown(travel_plan, md_path)
    console.print(f"\n[green]Report saved:[/green] {md_path.resolve()}")

    # Optional PDF
    if pdf:
        pdf_path = md_path.with_suffix(".pdf")
        try:
            generator.save_pdf(travel_plan, pdf_path)
            console.print(f"[green]PDF saved:[/green] {pdf_path.resolve()}")
        except ImportError as e:
            console.print(f"[yellow]{e}[/yellow]")

    # Optional email
    if email:
        from travelagent.delivery.email_sender import EmailSender
        sender = EmailSender()
        sender.send(
            recipient=email,
            subject=f"Your {destination} Travel Plan",
            markdown_path=md_path,
        )


@cli.command()
@click.option("--set-model", default=None, help="Set the default LLM model.")
def config_cmd(set_model: str | None) -> None:
    """Show or update TravelAgent configuration."""
    if set_model:
        console.print(f"[yellow]Model override via CLI is not persisted yet.[/yellow]")
        console.print(f"Set [bold]TRAVELAGENT_MODEL={set_model}[/bold] in your .env file.")
        return

    console.print("[bold]Current Configuration[/bold]")
    console.print(f"  Model:          {config.model}")
    console.print(f"  Max iterations: {config.max_iterations}")
    console.print(f"  Temperature:    {config.temperature}")


# Alias so `travelagent config` works
cli.add_command(config_cmd, name="config")


if __name__ == "__main__":
    cli()
