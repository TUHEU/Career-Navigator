import React from 'react'

interface Props { children: React.ReactNode; fallback?: React.ReactNode; label?: string }
// Catches render errors so a failing widget (e.g. the map) never blanks the whole app.
export default class ErrorBoundary extends React.Component<Props, { error: Error | null }> {
  state = { error: null as Error | null }
  static getDerivedStateFromError(error: Error) { return { error } }
  componentDidCatch(error: Error) { console.error(`[${this.props.label || 'app'}]`, error) }
  render() {
    if (!this.state.error) return this.props.children
    if (this.props.fallback !== undefined) return this.props.fallback
    return (
      <div className="auth"><div className="card auth-card" style={{ maxWidth: 440, textAlign: 'center' }}>
        <h2>Something went wrong</h2><p className="muted">The page hit an unexpected problem. Your data is safe.</p>
        <button className="btn btn-primary" onClick={() => { location.hash = ''; location.reload() }}>Reload the app</button>
      </div></div>
    )
  }
}
