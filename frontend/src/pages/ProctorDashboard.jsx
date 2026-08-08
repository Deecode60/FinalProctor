import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import useMe from '../hooks/useMe'
import ProctorLayout from '../proctor/ProctorLayout'
import Overview from '../proctor/Overview'
import MyExams from '../proctor/MyExams'
import ExamHistory from '../proctor/ExamHistory'
import ExamDetail from '../proctor/ExamDetail'
import FlaggedEvents from '../proctor/FlaggedEvents'
import '../styles/proctor.css'

function PageSlot({ active, children }) {
  return <div className={`page-slot${active ? ' active' : ''}`}>{children}</div>
}

export default function ProctorDashboard() {
  const navigate = useNavigate()
  const { me, loading, error, setMe } = useMe()

  const [page, setPage] = useState(() => {
    const saved = sessionStorage.getItem('proctor_page')
    return (saved && saved !== 'exam-detail') ? saved : 'overview'
  })
  const [examDetail,       setExamDetail]       = useState(null)
  const [examDetailSource, setExamDetailSource] = useState('exams') // where exam-detail was opened from

  useEffect(() => {
    if (loading) return
    if (error || !me) { navigate('/login', { replace: true }); return }
    const role = me.role
    if (role === 'institution_admin') {
      navigate('/dashboard/admin', { replace: true })
    } else if (role !== 'proctor') {
      navigate('/login', { replace: true })
    }
  }, [me, loading, error, navigate])

  function handleSelectExam(exam, source = 'exams') {
    setExamDetail(exam)
    setExamDetailSource(source)
    setPage('exam-detail')
    // don't persist exam-detail to sessionStorage
  }

  function handleNavTo(key) {
    if (key !== 'exam-detail') setExamDetail(null)
    setPage(key)
    if (key !== 'exam-detail') sessionStorage.setItem('proctor_page', key)
  }

  if (loading || !me) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
        <span className="spin" style={{ width: 32, height: 32, borderWidth: 3 }} />
      </div>
    )
  }

  return (
    <ProctorLayout
      me={me}
      onMeUpdate={setMe}
      page={page}
      setPage={handleNavTo}
      examLabel={examDetail?.exam_name ?? examDetail?.name}
    >
      <PageSlot active={page === 'overview'}>
        <Overview onNavigate={handleNavTo} />
      </PageSlot>

      <PageSlot active={page === 'exams'}>
        <MyExams onSelectExam={handleSelectExam} />
      </PageSlot>

      <PageSlot active={page === 'exam-history'}>
        <ExamHistory onSelectExam={(exam) => handleSelectExam(exam, 'exam-history')} />
      </PageSlot>

      <PageSlot active={page === 'flags'}>
        <FlaggedEvents />
      </PageSlot>

      {examDetail && (
        <PageSlot active={page === 'exam-detail'}>
          <ExamDetail
            exam={examDetail}
            onBack={() => handleNavTo(examDetailSource)}
            backLabel={examDetailSource === 'exam-history' ? 'Back to Exam History' : 'Back to My Exams'}
          />
        </PageSlot>
      )}
    </ProctorLayout>
  )
}
