import { useCallback, useEffect, useMemo, useState } from 'react'
import './App.css'

const API = '/api'
const STATUSES = ['present', 'half_day', 'leave', 'absent']

const statusLabels = {
  present: 'Present',
  half_day: 'Half Day',
  leave: 'Leave',
  absent: 'Absent',
}

const money = (paise) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(paise / 100)

const dateKey = (date) => {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const formatDate = (date) =>
  new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date)

function App() {
  const [month, setMonth] = useState(() => {
    const today = new Date()
    return new Date(today.getFullYear(), today.getMonth(), 1)
  })
  const [records, setRecords] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [showForm, setShowForm] = useState(false)
  const [selectedRecord, setSelectedRecord] = useState(null)
  const [form, setForm] = useState({
    work_date: dateKey(new Date()),
    status: 'present',
    daily_wage: '',
    notes: '',
  })

  const start = dateKey(month)
  const end = dateKey(new Date(month.getFullYear(), month.getMonth() + 1, 0))

  const loadRecords = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const response = await fetch(
        `${API}/attendance?start=${start}&end=${end}`,
      )
      if (!response.ok) throw new Error('Could not load attendance records')
      setRecords(await response.json())
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [start, end])

  useEffect(() => {
    loadRecords()
  }, [loadRecords])

  const stats = useMemo(() => {
    const result = {
      present: 0,
      half_day: 0,
      leave: 0,
      absent: 0,
      earnings: 0,
    }

    for (const record of records) {
      result[record.status]++
      if (record.status === 'present') {
        result.earnings += record.daily_wage_paise
      } else if (record.status === 'half_day') {
        result.earnings += record.daily_wage_paise / 2
      }
    }

    return result
  }, [records])

  const calendarDays = useMemo(() => {
    const firstDay = month.getDay()
    const offset = (firstDay + 6) % 7
    const count = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate()
    return [
      ...Array(offset).fill(null),
      ...Array.from({ length: count }, (_, i) => i + 1),
    ]
  }, [month])

  const recordMap = useMemo(
    () => new Map(records.map((record) => [record.work_date, record])),
    [records],
  )

  const changeMonth = (amount) => {
    setMonth((current) =>
      new Date(current.getFullYear(), current.getMonth() + amount, 1),
    )
  }

  const submitAttendance = async (event) => {
    event.preventDefault()

    const dailyWagePaise = Math.round(Number(form.daily_wage) * 100)

    if (!Number.isSafeInteger(dailyWagePaise) || dailyWagePaise <= 0) {
      setError('Enter a valid daily wage greater than zero.')
      return
    }

    setSaving(true)
    setError('')

    try {
      const response = await fetch(`${API}/attendance`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          work_date: form.work_date,
          status: form.status,
          daily_wage_paise: dailyWagePaise,
          notes: form.notes || null,
        }),
      })

      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || 'Could not save attendance')
      }

      setShowForm(false)
      await loadRecords()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const openForm = (date = dateKey(new Date())) => {
    setForm((current) => ({ ...current, work_date: date }))
    setShowForm(true)
  }

  const today = dateKey(new Date())

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">F</div>
          <span>fidger</span>
        </div>

        <div className="nav-label">WORKSPACE</div>
        <nav>
          <a className="nav-item active" href="#attendance">
            <span>▦</span> Attendance
          </a>
          <a className="nav-item disabled" href="#salary">
            <span>₹</span> Salary
            <small>Coming soon</small>
          </a>
          <a className="nav-item disabled" href="#finance">
            <span>◈</span> Finance
            <small>Coming soon</small>
          </a>
          <a className="nav-item disabled" href="#reports">
            <span>▤</span> Reports
            <small>Coming soon</small>
          </a>
        </nav>

        <div className="sidebar-footer">
          <div className="avatar">A</div>
          <div>
            <strong>Personal workspace</strong>
            <span>Private account</span>
          </div>
        </div>
      </aside>

      <section className="main-content" id="attendance">
        <header className="topbar">
          <div>
            <span className="eyebrow">WORKSPACE / ATTENDANCE</span>
            <h1>Attendance</h1>
            <p>Track your working days and daily earnings.</p>
          </div>
          <button className="primary-button" onClick={() => openForm()}>
            <span>＋</span> Add attendance
          </button>
        </header>

        {error && (
          <div className="error-banner">
            {error}
            <button onClick={() => setError('')}>×</button>
          </div>
        )}

        <section className="stats-grid">
          <article className="stat-card">
            <span className="stat-icon green">✓</span>
            <span className="stat-label">Present days</span>
            <strong>{stats.present}</strong>
            <small>This month</small>
          </article>
          <article className="stat-card">
            <span className="stat-icon amber">◐</span>
            <span className="stat-label">Half days</span>
            <strong>{stats.half_day}</strong>
            <small>This month</small>
          </article>
          <article className="stat-card">
            <span className="stat-icon red">₹</span>
            <span className="stat-label">Salary earned</span>
            <strong>{money(stats.earnings)}</strong>
            <small>Based on recorded attendance</small>
          </article>
          <article className="stat-card">
            <span className="stat-icon blue">▦</span>
            <span className="stat-label">Days recorded</span>
            <strong>{records.length}</strong>
            <small>This month</small>
          </article>
        </section>

        <section className="content-grid">
          <article className="panel calendar-panel">
            <div className="panel-header">
              <div>
                <h2>Attendance calendar</h2>
                <p>Select a day to record attendance.</p>
              </div>
              <div className="month-controls">
                <button onClick={() => changeMonth(-1)} aria-label="Previous month">‹</button>
                <strong>
                  {month.toLocaleDateString('en-IN', {
                    month: 'long',
                    year: 'numeric',
                  })}
                </strong>
                <button onClick={() => changeMonth(1)} aria-label="Next month">›</button>
              </div>
            </div>

            <div className="calendar">
              {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day) => (
                <div className="weekday" key={day}>{day}</div>
              ))}

              {calendarDays.map((day, index) => {
                if (!day) return <div className="empty-day" key={`empty-${index}`} />

                const key = dateKey(new Date(month.getFullYear(), month.getMonth(), day))
                const record = recordMap.get(key)
                const isToday = key === today

                return (
                  <button
                    key={key}
                    className={`calendar-day ${record ? record.status : ''} ${isToday ? 'today' : ''}`}
                    onClick={() => record ? setSelectedRecord(record) : openForm(key)}
                    title={record ? `View ${statusLabels[record.status]}` : 'Add attendance'}
                  >
                    <span>{day}</span>
                    {record && <i />}
                  </button>
                )
              })}
            </div>

            <div className="legend">
              {STATUSES.map((status) => (
                <span key={status}>
                  <i className={status} /> {statusLabels[status]}
                </span>
              ))}
            </div>
          </article>

          <article className="panel records-panel">
            <div className="panel-header">
              <div>
                <h2>Recent attendance</h2>
                <p>Your recorded working days.</p>
              </div>
            </div>

            {loading ? (
              <div className="empty-state">Loading attendance…</div>
            ) : records.length === 0 ? (
              <div className="empty-state">
                <span>▦</span>
                <strong>No attendance yet</strong>
                <p>Add your first attendance record.</p>
                <button className="text-button" onClick={() => openForm()}>
                  Add attendance
                </button>
              </div>
            ) : (
              <div className="record-list">
                {[...records].reverse().slice(0, 8).map((record) => (
                  <div className="record-row" key={record.id}>
                    <button
                      className="record-row-button"
                      onClick={() => setSelectedRecord(record)}
                      aria-label={`View attendance for ${record.work_date}`}
                    >
                    <div className="record-date">
                      <strong>{new Date(`${record.work_date}T12:00:00`).getDate()}</strong>
                      <span>{new Date(`${record.work_date}T12:00:00`).toLocaleDateString('en-IN', { month: 'short' })}</span>
                    </div>
                    <div className="record-info">
                      <strong>{formatDate(new Date(`${record.work_date}T12:00:00`))}</strong>
                      <span>{record.notes || 'No notes'}</span>
                    </div>
                    <span className={`status-pill ${record.status}`}>
                      {statusLabels[record.status]}
                    </span>
                    </button>
                  </div>
                ))}
              </div>
            )}
          </article>
        </section>

        <footer className="page-footer">
          <span>Fidger · Personal management</span>
          <span>All amounts in INR (₹)</span>
        </footer>
      </section>

      {selectedRecord && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setSelectedRecord(null)
        }}>
          <section className="attendance-form detail-modal">
            <div className="form-header">
              <div>
                <span className="eyebrow">ATTENDANCE DETAILS</span>
                <h2>{formatDate(new Date(`${selectedRecord.work_date}T12:00:00`))}</h2>
              </div>
              <button
                type="button"
                className="close-button"
                onClick={() => setSelectedRecord(null)}
              >×</button>
            </div>

            <div className="detail-item">
              <span>Status</span>
              <strong className={`status-pill ${selectedRecord.status}`}>
                {statusLabels[selectedRecord.status]}
              </strong>
            </div>
            <div className="detail-item">
              <span>Daily wage</span>
              <strong>{money(selectedRecord.daily_wage_paise)}</strong>
            </div>
            <div className="detail-item">
              <span>Salary earned</span>
              <strong>
                {money(
                  selectedRecord.daily_wage_paise *
                  (selectedRecord.status === 'present' ? 1 :
                    selectedRecord.status === 'half_day' ? 0.5 : 0)
                )}
              </strong>
            </div>
            <div className="detail-item">
              <span>Notes</span>
              <strong>{selectedRecord.notes || 'No notes'}</strong>
            </div>
            <p className="detail-note">
              Attendance corrections will be available with ledger-safe reversal support.
            </p>
            <div className="form-actions">
              <button
                type="button"
                className="primary-button"
                onClick={() => setSelectedRecord(null)}
              >Close</button>
            </div>
          </section>
        </div>
      )}

      {showForm && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setShowForm(false)
        }}>
          <form className="attendance-form" onSubmit={submitAttendance}>
            <div className="form-header">
              <div>
                <span className="eyebrow">ATTENDANCE</span>
                <h2>Record a day</h2>
              </div>
              <button type="button" className="close-button" onClick={() => setShowForm(false)}>×</button>
            </div>

            <label>
              Work date
              <input
                type="date"
                value={form.work_date}
                required
                onChange={(event) => setForm({ ...form, work_date: event.target.value })}
              />
            </label>

            <label>
              Attendance status
              <select
                value={form.status}
                onChange={(event) => setForm({ ...form, status: event.target.value })}
              >
                {STATUSES.map((status) => (
                  <option value={status} key={status}>{statusLabels[status]}</option>
                ))}
              </select>
            </label>

            <label>
              Daily wage (₹)
              <input
                type="number"
                min="0.01"
                step="0.01"
                required
                value={form.daily_wage}
                onChange={(event) => setForm({ ...form, daily_wage: event.target.value })}
              />
            </label>

            <label>
              Notes <span className="optional">Optional</span>
              <textarea
                rows="3"
                maxLength="500"
                placeholder="Add a note about this day…"
                value={form.notes}
                onChange={(event) => setForm({ ...form, notes: event.target.value })}
              />
            </label>

            <div className="form-actions">
              <button type="button" className="secondary-button" onClick={() => setShowForm(false)}>
                Cancel
              </button>
              <button className="primary-button" disabled={saving}>
                {saving ? 'Saving…' : 'Save attendance'}
              </button>
            </div>
          </form>
        </div>
      )}
    </main>
  )
}

export default App
