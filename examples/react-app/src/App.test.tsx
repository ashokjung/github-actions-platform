import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from './App'
import { totalBudget } from './budget'

describe('totalBudget', () => {
  it('sums budgets', () => {
    expect(
      totalBudget([
        { id: 1, name: 'a', budget: 10 },
        { id: 2, name: 'b', budget: 5 },
      ]),
    ).toBe(15)
  })
})

describe('App', () => {
  it('adds a campaign and updates the total', () => {
    render(<App />)
    fireEvent.change(screen.getByLabelText('name'), { target: { value: 'Spring' } })
    fireEvent.change(screen.getByLabelText('budget'), { target: { value: '250' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add' }))
    expect(screen.getByText('Spring: 250')).toBeInTheDocument()
    expect(screen.getByTestId('total')).toHaveTextContent('Total budget: 250')
  })

  it('ignores invalid input', () => {
    render(<App />)
    fireEvent.change(screen.getByLabelText('budget'), { target: { value: '-1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add' }))
    expect(screen.getByTestId('total')).toHaveTextContent('Total budget: 0')
  })
})
