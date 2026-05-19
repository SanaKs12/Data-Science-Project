import ErrorBoundary from './ErrorBoundary.jsx'
import Dashboard from './Dashboard.jsx'

export default function App() {
  return (
    <ErrorBoundary>
      <Dashboard />
    </ErrorBoundary>
  )
}
