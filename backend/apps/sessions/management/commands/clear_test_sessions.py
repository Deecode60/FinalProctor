from django.core.management.base import BaseCommand

from apps.sessions.models import EventLog, FlaggedEvent, ProctoringSession


class Command(BaseCommand):
    help = 'Delete all proctoring sessions, flags, and event logs. Use before a clean demo run.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--yes', action='store_true',
            help='Skip the confirmation prompt'
        )

    def handle(self, *args, **options):
        sessions = ProctoringSession.objects.count()
        flags    = FlaggedEvent.objects.count()
        logs     = EventLog.objects.count()

        self.stdout.write(
            self.style.WARNING(
                f'\nThis will permanently delete:\n'
                f'  {sessions} proctoring sessions\n'
                f'  {logs} event logs\n'
                f'  {flags} flagged events\n'
            )
        )

        if not options['yes']:
            answer = input('Type YES to confirm: ')
            if answer.strip() != 'YES':
                self.stdout.write(self.style.ERROR('Aborted.'))
                return

        FlaggedEvent.objects.all().delete()
        EventLog.objects.all().delete()
        ProctoringSession.objects.all().delete()

        self.stdout.write(self.style.SUCCESS(
            'Done. All sessions, logs, and flags have been cleared.'
        ))
