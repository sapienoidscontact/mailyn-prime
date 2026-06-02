import { Component } from 'react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null, info: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error, info) {
    this.setState({ info })
    console.error('[ErrorBoundary] Render error:', error, info)
  }

  render() {
    if (this.state.error) {
      return (
        <div style={{
          background: '#111827', color: '#f9fafb', fontFamily: 'monospace',
          padding: '32px', minHeight: '100vh', boxSizing: 'border-box',
        }}>
          <h1 style={{ color: '#f87171', fontSize: '20px', marginBottom: '12px' }}>
            ⚠ App crashed — check DevTools (F12)
          </h1>
          <p style={{ color: '#9ca3af', marginBottom: '8px', fontSize: '14px' }}>
            {String(this.state.error)}
          </p>
          {this.state.info?.componentStack && (
            <pre style={{
              background: '#1f2937', padding: '16px', borderRadius: '8px',
              color: '#6b7280', fontSize: '11px', overflow: 'auto',
              maxHeight: '400px', whiteSpace: 'pre-wrap',
            }}>
              {this.state.info.componentStack}
            </pre>
          )}
          <button
            onClick={() => window.location.reload()}
            style={{
              marginTop: '20px', padding: '8px 16px', background: '#059669',
              color: 'white', border: 'none', borderRadius: '6px',
              cursor: 'pointer', fontSize: '13px',
            }}
          >
            Reload app
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
