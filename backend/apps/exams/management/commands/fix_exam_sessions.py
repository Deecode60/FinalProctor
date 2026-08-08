from django.core.management.base import BaseCommand

from apps.exams.models import ExamRecord
from apps.institutions.models import AcademicSession


class Command(BaseCommand):
    help = 'Set academic_session on exams that have it as NULL, using the institution current session'

    def handle(self, *args, **options):
        current_sessions = AcademicSession.objects.filter(
            is_current=True,
            institution__isnull=False,
        ).select_related('institution')

        if not current_sessions.exists():
            self.stdout.write(self.style.ERROR(
                'No current sessions found. Mark a session as current first.'
            ))
            return

        total_updated = 0
        for session in current_sessions:
            updated = ExamRecord.objects.filter(
                institution=session.institution,
                academic_session__isnull=True,
            ).update(academic_session=session)
            if updated:
                self.stdout.write(self.style.SUCCESS(
                    f'  {session.institution.name}: linked {updated} exam(s) to "{session.name}"'
                ))
            else:
                self.stdout.write(
                    f'  {session.institution.name}: no NULL-session exams found'
                )
            total_updated += updated

        if total_updated == 0:
            self.stdout.write(self.style.WARNING(
                'No exams with NULL academic_session were found. '
                'If sessions still show 0 exams, restart the Django dev server.'
            ))
        else:
            self.stdout.write(self.style.SUCCESS(f'\nDone. {total_updated} exam(s) updated total.'))
