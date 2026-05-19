import { Component } from 'react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  render() {
    if (this.state.error) {
      return (
        <div
          style={{
            minHeight: '100vh',
            padding: '2rem',
            background: '#450a0a',
            color: '#fecaca',
            fontFamily: 'system-ui, sans-serif',
          }}
        >
          <h1 style={{ marginTop: 0 }}>UI error</h1>
          <pre
            style={{
              whiteSpace: 'pre-wrap',
              wordBreak: 'break-word',
              fontSize: '14px',
            }}
          >
            {String(this.state.error?.message ?? this.state.error)}
          </pre>
          <p style={{ color: '#fca5a5', marginTop: '1rem' }}>
            Open DevTools (F12) → Console for the full stack trace.
          </p>
        </div>
      )
    }
    return this.props.children
  }
}
