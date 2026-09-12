"""Delete users with all their data — by e-mail, or every demo account older than N days.

    manage.py delete_user alice@example.com bob@example.com --yes
    manage.py delete_user --demo-older-than 7 --dry-run
    manage.py delete_user --demo-older-than 7 --yes

Portfolios, positions, transactions, proposals, decisions, notifications, Sofia chats and
actions, risk-profile versions and pseudonymous research events are removed together with
the user row (see ``AccountDeletionService``). Superusers need ``--force``.
"""

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.users.models import User
from apps.users.services import AccountDeletionService, DeletionReport


class Command(BaseCommand):
    help = "Delete users and everything linked to them (by e-mail or stale demo accounts)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("emails", nargs="*", help="e-mail addresses of the users to delete")
        parser.add_argument(
            "--demo-older-than",
            type=int,
            metavar="DAYS",
            help="also delete every demo account created more than DAYS days ago",
        )
        parser.add_argument("--dry-run", action="store_true", help="only report what would go")
        parser.add_argument("--yes", action="store_true", help="do not ask for confirmation")
        parser.add_argument("--force", action="store_true", help="allow deleting superusers")
        parser.add_argument(
            "--keep-research-events",
            action="store_true",
            help="keep the pseudonymous research interaction log",
        )

    def handle(self, *args, **options) -> None:
        service = AccountDeletionService()
        users: list[User] = []
        for email in options["emails"]:
            user = User.objects.filter(email__iexact=email).first()
            if user is None:
                raise CommandError(f"no user with e-mail {email}")
            users.append(user)
        if options["demo_older_than"] is not None:
            users.extend(service.stale_demo_users(options["demo_older_than"]))
        users = list({u.pk: u for u in users}.values())  # an e-mail may also be a stale demo
        if not users:
            raise CommandError("nothing to delete: give e-mails and/or --demo-older-than DAYS")

        superusers = [u.email for u in users if u.is_superuser]
        if superusers and not options["force"]:
            raise CommandError(f"refusing to delete superusers without --force: {superusers}")

        keep = options["keep_research_events"]
        reports = [service.preview(u, keep_research_events=keep) for u in users]
        for report in reports:
            self._print(report)
        self.stdout.write(f"{len(reports)} user(s), {sum(r.total for r in reports)} linked rows")

        if options["dry_run"]:
            self.stdout.write(self.style.WARNING("dry run: nothing deleted"))
            return
        if not options["yes"]:
            answer = input("Delete permanently? [y/N] ")
            if answer.strip().lower() != "y":
                self.stdout.write("aborted")
                return
        for user in users:
            service.delete(user, keep_research_events=keep)
        self.stdout.write(self.style.SUCCESS(f"deleted {len(users)} user(s)"))

    def _print(self, report: DeletionReport) -> None:
        details = ", ".join(f"{k} {v}" for k, v in report.counts.items() if v)
        self.stdout.write(f"  {report.email}: {details or 'no linked data'}")
