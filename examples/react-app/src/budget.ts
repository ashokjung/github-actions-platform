export interface Campaign {
  id: number
  name: string
  budget: number
}

export function totalBudget(campaigns: Campaign[]): number {
  return campaigns.reduce((sum, c) => sum + c.budget, 0)
}
