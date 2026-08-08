from django.db.models import Q


def exam_session_q(exam):
    """
    Return a Q object that matches ProctoringSession rows for the given ExamRecord,
    including LTI sessions that were created without an exam_code custom claim
    (so their exam_record FK is NULL).

    Matching priority:
    1. Direct FK link (exam_record = exam)
    2. lms_exam_id match — if the admin has entered the Moodle resource_link_id on
       the ExamRecord, sessions launched from that Moodle activity match here.
    3. Case-insensitive name match — works when the Moodle activity title equals the
       exam_name set in the system (rename the Moodle activity to match).
    """
    q = Q(exam_record=exam)

    if exam.lms_exam_id:
        q |= Q(
            exam_record__isnull=True,
            lms_exam_id=exam.lms_exam_id,
            institution=exam.institution,
        )

    q |= Q(
        exam_record__isnull=True,
        lms_exam_name__iexact=exam.exam_name,
        institution=exam.institution,
    )

    return q
