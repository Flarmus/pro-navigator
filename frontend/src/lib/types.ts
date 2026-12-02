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

// ---------- диагностика и гипотезы ----------

export type HypothesisStatus = 'testing' | 'confirmed' | 'doubtful' | 'rejected'

export const HYPOTHESIS_STATUS_LABEL: Record<HypothesisStatus, string> = {
  testing: 'Проверяем',
  confirmed: 'Подтверждается',
  doubtful: 'Есть сомнения',
  rejected: 'Не подошла',
}

export interface Question {
  id: string
  text: string
}

export interface Subject {
  id: string
  name: string
}

export interface DiagnosticInput {
  source: 'questionnaire' | 'manual' | 'import'
  riasec?: number[]
  klimov?: number[]
  answers?: Record<string, number>
  strong_subjects: string[]
  interests_text?: string
}

export interface Explanation {
  why: string
  risks: string
  how_to_check: string[]
}

export interface Hypothesis {
  id: string
  rank: number
  score: number
  confidence: number
  status: HypothesisStatus
  components: Record<string, number>
  explanation: Explanation
  explanation_source: string
  profession: ProfessionBrief
  updated_at: string
}

export interface Signal {
  phrase: string
  polarity: number
  target_id: string
  target_name: string
  similarity: number
}

export interface Diagnostic {
  id: string
  source: DiagnosticInput['source']
  riasec: number[] | null
  klimov: number[] | null
  strong_subjects: string[]
  interests_text: string | null
  signals: Signal[]
  created_at: string
  hypotheses: Hypothesis[]
}

export const RIASEC_LABEL = ['Практик', 'Исследователь', 'Творец', 'Помогающий', 'Лидер', 'Организатор']
export const KLIMOV_LABEL = ['Природа', 'Техника', 'Человек', 'Знаковые системы', 'Художественный образ']

export const COMPONENT_LABEL: Record<string, string> = {
  riasec: 'Интересы (RIASEC)',
  klimov: 'Тип профессий (Климов)',
  subjects: 'Сильные предметы',
  text: 'Ваш рассказ о себе',
  demand: 'Спрос в регионе',
  access: 'Доступность рядом',
}
