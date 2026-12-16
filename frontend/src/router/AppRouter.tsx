import { lazy, Suspense, type ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useParams } from 'react-router-dom'
import { useAuthStore } from '../stores/authStore'
import { isAdminPreview } from '../admin/mode'

const AppShell = lazy(() =>
  import('../components/AppShell').then(({ AppShell: component }) => ({ default: component })),
)
const AiTutorPage = lazy(() => import('../pages/AiTutorPage'))
const SelfCheckPage = lazy(() => import('../pages/SelfCheckPage'))
const LoginPage = lazy(() => import('../pages/LoginPage').then(({ LoginPage: component }) => ({ default: component })))
const ForgotPasswordPage = lazy(() =>
  import('../pages/ForgotPasswordPage').then(({ ForgotPasswordPage: component }) => ({ default: component })),
)
const NewQuestionPage = lazy(() =>
  import('../pages/NewQuestionPage').then(({ NewQuestionPage: component }) => ({ default: component })),
)
const QuestionDetailPage = lazy(() =>
  import('../pages/QuestionDetailPage').then(({ QuestionDetailPage: component }) => ({ default: component })),
)
const QuestionsPage = lazy(() =>
  import('../pages/QuestionsPage').then(({ QuestionsPage: component }) => ({ default: component })),
)
const RegisterPage = lazy(() =>
  import('../pages/RegisterPage').then(({ RegisterPage: component }) => ({ default: component })),
)
const ReputationPage = lazy(() =>
  import('../pages/ReputationPage').then(({ ReputationPage: component }) => ({ default: component })),
)
const TagsPage = lazy(() => import('../pages/TagsPage').then(({ TagsPage: component }) => ({ default: component })))
const CoursesPage = lazy(() =>
  import('../pages/CoursesPage').then(({ CoursesPage: component }) => ({ default: component })),
)
const ProfilePage = lazy(() =>
  import('../pages/ProfilePage').then(({ ProfilePage: component }) => ({ default: component })),
)
const AccountPage = lazy(() =>
  import('../pages/AccountPage').then(({ AccountPage: component }) => ({ default: component })),
)
const NotificationsPage = lazy(() =>
  import('../pages/NotificationsPage').then(({ NotificationsPage: component }) => ({ default: component })),
)
const LeaderboardPage = lazy(() =>
  import('../pages/LeaderboardPage').then(({ LeaderboardPage: component }) => ({ default: component })),
)
const AdminEntryPage = lazy(() =>
  import('../pages/AdminEntryPage').then(({ AdminEntryPage: component }) => ({ default: component })),
)
const AdminPreviewPage = isAdminPreview
  ? lazy(() => import('../pages/AdminPreviewPage').then(({ AdminPreviewPage: component }) => ({ default: component })))
  : null

function PageLoading() {
  return (
    <div className="page-loading" role="status">
      正在加载页面...
    </div>
  )
}

function QuestionDetailRoute() {
  const { questionId } = useParams()
  return <QuestionDetailPage key={questionId} />
}

function ProtectedRoute({ children }: { children: ReactNode }) {
  const accessToken = useAuthStore((state) => state.accessToken)
  return accessToken ? children : <Navigate to="/login" replace />
}

export function AppRouter() {
  return (
    <BrowserRouter>
      <Suspense fallback={<PageLoading />}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route element={<AppShell />}>
            <Route path="/ai-tutor" element={<AiTutorPage />} />
            <Route path="/self-check" element={<SelfCheckPage />} />
            <Route index element={<Navigate to="/questions" replace />} />
            <Route path="/questions" element={<QuestionsPage />} />
            <Route path="/tags" element={<TagsPage />} />
            <Route path="/courses" element={<CoursesPage />} />
            <Route path="/leaderboard" element={<LeaderboardPage />} />
            <Route path="/users/:userId" element={<ProfilePage />} />
            <Route
              path="/notifications"
              element={
                <ProtectedRoute>
                  <NotificationsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/account"
              element={
                <ProtectedRoute>
                  <AccountPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin"
              element={
                <ProtectedRoute>
                  <AdminEntryPage />
                </ProtectedRoute>
              }
            />
            {AdminPreviewPage && <Route path="/admin/preview" element={<AdminPreviewPage />} />}
            <Route
              path="/reputation"
              element={
                <ProtectedRoute>
                  <ReputationPage />
                </ProtectedRoute>
              }
            />
            <Route path="/questions/:questionId" element={<QuestionDetailRoute />} />
            <Route
              path="/questions/new"
              element={
                <ProtectedRoute>
                  <NewQuestionPage />
                </ProtectedRoute>
              }
            />
          </Route>
          <Route path="*" element={<Navigate to="/questions" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
