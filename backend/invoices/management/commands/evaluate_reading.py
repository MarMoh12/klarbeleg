import time
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from invoices import ai
from invoices.evaluation import FIELDS, cases, compare


class Command(BaseCommand):
    help = "Misst die Trefferquote des Auslesens mit KI am Testsatz und gibt eine Markdown-Tabelle aus."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--model", help="Modell statt OPENAI_MODEL")
        parser.add_argument("--save-files", help="Ordner, in den die Testrechnungen geschrieben werden")

    def handle(self, *args: Any, **options: Any) -> None:
        if options["save_files"]:
            from pathlib import Path

            folder = Path(options["save_files"])
            folder.mkdir(parents=True, exist_ok=True)
            for case in cases():
                extension = "jpg" if case.kind == "photo" else "pdf"
                (folder / f"{case.name}.{extension}").write_bytes(case.content)
            return
        if not settings.OPENAI_API_KEY:
            raise CommandError("OPENAI_API_KEY fehlt.")
        if options["model"]:
            settings.OPENAI_MODEL = options["model"]

        rows = []
        hits = {name: 0 for name, _ in FIELDS}
        tokens_in = tokens_out = 0
        seconds = 0.0
        all_cases = cases()
        for case in all_cases:
            if case.kind == "pdf":
                text, images = ai.page_text(case.content), []
            elif case.kind == "scan":
                text, images = "", ai.page_images(case.content)
            else:
                text, images = "", [case.content]
            start = time.monotonic()
            completion = ai.complete(ai.build_content(text, images))
            seconds += time.monotonic() - start
            tokens_in += completion.input_tokens
            tokens_out += completion.output_tokens
            result = ai.parse(completion.content)
            matches = compare(case.truth, result.data)
            for name, ok in matches.items():
                hits[name] += ok
            wrong = [label for name, label in FIELDS if not matches[name]]
            rows.append(f"| {case.name} | {', '.join(wrong) or 'alles richtig'} |")
            self.stderr.write(f"{case.name}: {', '.join(wrong) or 'ok'}")

        count = len(all_cases)
        cost = ai.cost_of(tokens_in, tokens_out)
        out = self.stdout.write
        out(f"Modell: `{settings.OPENAI_MODEL}`, {count} Rechnungen\n")
        out("| Feld | Treffer | Quote |\n|---|---:|---:|")
        for name, label in FIELDS:
            out(f"| {label} | {hits[name]} von {count} | {hits[name] * 100 // count} % |")
        total = sum(hits.values())
        possible = count * len(FIELDS)
        out(f"| **Alle Felder** | {total} von {possible} | {total * 100 // possible} % |\n")
        out("| Rechnung | Abweichungen |\n|---|---|")
        for row in rows:
            out(row)
        per_invoice = (cost / count).quantize(Decimal("0.00001"))
        out(
            f"\nToken: {tokens_in} Eingabe, {tokens_out} Ausgabe. Kosten: {cost:.4f} USD gesamt, "
            f"{per_invoice} USD je Rechnung. Dauer im Schnitt {seconds / count:.1f} Sekunden."
        )
