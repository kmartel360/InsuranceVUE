"""Flask CLI reporting for the legacy policy rewrite importer."""

import csv
import io
import json

import click

from .service import LegacyImportError, convert_imported_commercial, drift_report, run_import


def _report_text(report, output_format):
    if output_format == "json":
        return json.dumps(report, indent=2, default=str) + "\n"

    rows = report.get("chains", report.get("differences", []))
    fields = sorted({key for row in rows for key in row})
    if not fields:
        fields = (
            ["chain_id", "status", "errors"]
            if report["mode"] != "drift_report"
            else ["legacy_policy_term_id", "legacy_transaction_id", "field", "legacy", "rewrite"]
        )
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({
            key: json.dumps(value, default=str) if isinstance(value, (dict, list)) else value
            for key, value in row.items()
        })
    return buffer.getvalue()


def register_cli(app):
    @app.cli.group("policy-rewrite")
    def policy_rewrite_cli():
        """Manage Policy Rewrite data imports and reports."""

    @policy_rewrite_cli.command("convert-imported-commercial")
    @click.option("--line-id", type=click.IntRange(min=1), required=True)
    @click.option("--operator", required=True, help="Operator recorded in the conversion audit.")
    @click.option("--commit", is_flag=True, help="Commit the conversion atomically; otherwise roll back.")
    def convert_commercial(line_id, operator, commit):
        """Discard unrecorded imported builder assets in favor of coded Commercial."""
        try:
            report = convert_imported_commercial(line_id=line_id, operator=operator, commit=commit)
        except LegacyImportError as error:
            raise click.ClickException(str(error)) from error
        click.echo(json.dumps(report, indent=2))

    @policy_rewrite_cli.command("import-legacy")
    @click.option("--operator", required=True, help="Operator recorded in the import audit log.")
    @click.option("--account-code", help="Limit the run to one account customer code.")
    @click.option("--chain-id", type=click.IntRange(min=1), help="Limit the run to one legacy policy chain.")
    @click.option("--commit", is_flag=True, help="Commit each ready chain in its own transaction.")
    @click.option("--dry-run", "dry_run", is_flag=True, help="Validate and report without saving (the default).")
    @click.option(
        "--drift-report",
        "drift_report_enabled",
        is_flag=True,
        help="Compare imported rewrite records with current legacy data.",
    )
    @click.option("--format", "output_format", type=click.Choice(["json", "csv"]), default="json", show_default=True)
    @click.option("--output", type=click.Path(writable=True, dir_okay=False, allow_dash=True), default="-", show_default=True)
    def import_legacy(operator, account_code, chain_id, commit, dry_run, drift_report_enabled, output_format, output):
        """Dry-run or commit issued legacy policy chains into Policy Rewrite."""
        if commit and dry_run:
            raise click.UsageError("--commit and --dry-run cannot be used together.")
        if drift_report_enabled and commit:
            raise click.UsageError("--drift-report is read-only and cannot be combined with --commit.")

        report = (
            drift_report(account_code=account_code, chain_id=chain_id)
            if drift_report_enabled
            else run_import(
                operator=operator,
                commit=commit and not dry_run,
                account_code=account_code,
                chain_id=chain_id,
            )
        )
        contents = _report_text(report, output_format)
        if output == "-":
            click.echo(contents, nl=False)
        else:
            with open(output, "w", encoding="utf-8", newline="") as stream:
                stream.write(contents)

        if report.get("blocked"):
            raise click.exceptions.Exit(1)
