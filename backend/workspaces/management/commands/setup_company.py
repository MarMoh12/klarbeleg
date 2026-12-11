import getpass
import os
from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser

from workspaces.models import Workspace
from workspaces.services import create_company


class Command(BaseCommand):
    help = "Richtet das Unternehmen und die erste Administration ein (Kundenbetrieb)."

    def add_arguments(self, parser: CommandParser) -> None:
        for name in ("company", "email", "first-name", "last-name"):
            parser.add_argument(f"--{name}", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        if Workspace.objects.filter(is_demo=False).exists():
            raise CommandError("Es ist bereits ein Unternehmen eingerichtet.")
        password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Passwort: ")
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        create_company(
            name=options["company"],
            email=options["email"],
            password=password,
            first_name=options["first_name"],
            last_name=options["last_name"],
        )
        self.stdout.write("Fertig. Sie können sich jetzt anmelden.")
