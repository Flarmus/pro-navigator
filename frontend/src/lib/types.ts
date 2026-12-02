export type Stage = 'discover' | 'try' | 'deepen' | 'choose' | 'employer'

export const STAGE_LABEL: Record<Stage, string> = {
  discover: 'Узнать',
  try: 'Попробовать',
  deepen: 'Углубиться',
  choose: 'Выбрать обучение',
  employer: 'Работодатель',
}

export interface ProfessionBrief {
  id: string
  name: string
  sector: string
  demand: number
}

export interface QualityIssue {
  level: 'error' | 'warning'
  code: string
  message: string
  node: string
}

export interface QualityReport {
  ok: boolean
  errors: number
  warnings: number
  counts: Record<string, number>
  coverage: Record<string, number>
  issues: QualityIssue[]
}

export interface NetworkNode {
  id: string
  label: string
  type: 'profession' | 'skill' | 'organization' | 'opportunity' | 'program'
  group: string | null
}

export interface NetworkEdge {
  source: string
  target: string
  type: string
}

export interface Network {
  nodes: NetworkNode[]
  edges: NetworkEdge[]
}
