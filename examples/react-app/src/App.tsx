import { useState } from 'react'
import './App.css'
import { totalBudget, type Campaign } from './budget'

function App() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [name, setName] = useState('')
  const [budget, setBudget] = useState('')

  const add = (event: React.FormEvent) => {
    event.preventDefault()
    const value = Number(budget)
    if (!name.trim() || Number.isNaN(value) || value < 0) return
    setCampaigns((list) => [...list, { id: list.length + 1, name: name.trim(), budget: value }])
    setName('')
    setBudget('')
  }

  return (
    <main>
      <h1>Campaigns</h1>
      <form onSubmit={add} aria-label="add campaign">
        <input aria-label="name" value={name} onChange={(e) => setName(e.target.value)} />
        <input aria-label="budget" value={budget} onChange={(e) => setBudget(e.target.value)} />
        <button type="submit">Add</button>
      </form>
      <ul>
        {campaigns.map((c) => (
          <li key={c.id}>
            {c.name}: {c.budget}
          </li>
        ))}
      </ul>
      <p data-testid="total">Total budget: {totalBudget(campaigns)}</p>
    </main>
  )
}

export default App
