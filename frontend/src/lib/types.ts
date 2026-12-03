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

// ---------- маршруты ----------

export type StepKind = 'opportunity' | 'program' | 'employer' | 'custom'
export type StepStatus = 'planned' | 'done' | 'skipped'

export interface MunicipalityRef {
  id: string
  name: string
}

export interface OrganizationCard {
  id: string
  name: string
  short_name: string
  kind: 'university' | 'college' | 'extra_education' | 'enterprise'
  website: string | null
  is_partner: boolean
  municipality: MunicipalityRef
}

export interface OpportunityCard {
  id: string
  title: string
  description: string
  format: string
  municipality: MunicipalityRef
  online: boolean
  starts_on: string | null
  ends_on: string | null
  schedule: string | null
  seats: number | null
  valid_until: string
  is_demo: boolean
  origin: DataOrigin
  source_url: string | null
  source_checked_at: string | null
}

export type DataOrigin = 'demo' | 'partner' | 'collected'

export interface ProgramCard {
  id: string
  name: string
  code: string
  level: 'spo' | 'bachelor' | 'specialist'
  exams: string[]
  after_grade: number
}

export interface RouteStep {
  id: string
  stage: Stage
  position: number
  kind: StepKind
  title: string
  note: string | null
  status: StepStatus
  origin: 'system' | 'counselor'
  opportunity: OpportunityCard | null
  program: ProgramCard | null
  organization: OrganizationCard | null
  feedback: Feedback | null
}

export interface Route {
  hypothesis: {
    id: string
    rank: number
    confidence: number
    status: HypothesisStatus
    profession: ProfessionBrief
  }
  steps: RouteStep[]
  comments: RouteComment[]
}

export interface RouteComment {
  id: string
  step_id: string | null
  author: string | null
  text: string
  created_at: string
}

export const STAGE_HINT: Record<Stage, string> = {
  discover: 'Познакомься с профессией: экскурсия или лекция',
  try: 'Попробуй сам на профпробе',
  deepen: 'Углубись: кружок, курс или проект',
  choose: 'Выбери, где учиться',
  employer: 'Узнай, где работать в регионе',
}

// ---------- ассистент ----------

export interface AssistantSource {
  n: number
  kind: 'profession' | 'opportunity' | 'program'
  id: string
  title: string
  subtitle: string
  cited: boolean
}

export interface AssistantAnswer {
  answer: string
  origin: string
  sources: AssistantSource[]
}

// ---------- обратная связь ----------

export interface FeedbackScales {
  interest: number
  competence: number
  environment: number
  future: number
}

export interface Feedback extends FeedbackScales {
  id: string
  comment: string | null
  sentiment: number
  evidence: number
  signals: Signal[]
  created_at: string
}

export interface HypothesisChange {
  id: string
  hypothesis_id: string
  kind: 'created' | 'feedback' | 'spillover' | 'counselor'
  confidence_before: number
  confidence_after: number
  status_before: HypothesisStatus
  status_after: HypothesisStatus
  reason: string
  created_at: string
  profession?: string
}

export interface FeedbackResult {
  feedback: Feedback
  changes: HypothesisChange[]
}

export const SCALE_QUESTIONS: { key: keyof FeedbackScales; question: string; low: string; high: string }[] = [
  { key: 'interest', question: 'Насколько было интересно?', low: 'скучно', high: 'очень интересно' },
  { key: 'competence', question: 'Получалось ли у тебя?', low: 'совсем нет', high: 'легко' },
  { key: 'environment', question: 'Понравились люди и обстановка?', low: 'нет', high: 'очень' },
  { key: 'future', question: 'Представляешь себя в этой профессии?', low: 'точно нет', high: 'да' },
]

// ---------- кабинет профориентолога ----------

export interface StudentSummary {
  id: string
  full_name: string
  grade: number | null
  school: string | null
  municipality: string | null
  diagnostic_at: string | null
  last_activity: string | null
  hypotheses: { id: string; rank: number; profession: string; confidence: number; status: HypothesisStatus }[]
  steps_done: number
  steps_total: number
  feedback_count: number
  flags: string[]
}

export interface JournalEntry {
  at: string
  hypothesis_id: string
  profession: string
  kind: 'event' | 'route' | 'comment'
  text: string
  actor: string | null
  event: HypothesisChange | null
}

export interface StudentDetail {
  student: { id: string; full_name: string; grade: number | null; school: string | null; municipality: string | null }
  diagnostic: Diagnostic | null
  routes: Route[]
  journal: JournalEntry[]
}

export interface OpportunityOption {
  id: string
  title: string
  format: string
  stage: Stage
  online: boolean
  municipality: MunicipalityRef
  organization: { id: string; short_name: string }
  starts_on: string | null
}

// ---------- партнёры и модерация ----------

export type PublicationStatus = 'draft' | 'pending' | 'published' | 'rejected' | 'archived'
export type Freshness = 'fresh' | 'expiring' | 'stale'

export const PUBLICATION_LABEL: Record<PublicationStatus, string> = {
  draft: 'Черновик',
  pending: 'На модерации',
  published: 'Опубликовано',
  rejected: 'Отклонено',
  archived: 'В архиве',
}

export const FORMAT_LABEL: Record<string, string> = {
  excursion: 'Экскурсия',
  lecture: 'Лекция',
  trial: 'Профпроба',
  club: 'Кружок',
  project: 'Проект',
  olympiad: 'Олимпиада',
  open_day: 'День открытых дверей',
  course: 'Курс',
  internship: 'Стажировка',
  target_training: 'Целевое обучение',
}

export interface PartnerOpportunity {
  id: string
  title: string
  description: string
  format: string
  stage: Stage
  grade_min: number
  grade_max: number
  municipality: MunicipalityRef
  online: boolean
  starts_on: string | null
  ends_on: string | null
  schedule: string | null
  seats: number | null
  valid_until: string
  status: PublicationStatus
  is_demo: boolean
  professions: ProfessionBrief[]
  skills: { id: string; name: string; category: string }[]
  freshness: Freshness
  in_routes: number
  moderation_comment: string | null
  organization: string
  origin: DataOrigin
  source_url: string | null
  source_checked_at: string | null
  evidence: Record<string, string>
  extracted_by: string | null
}

export interface CollectorSource {
  id: string
  name: string
  start_urls: string[]
  organization: string | null
  last_run: {
    started_at: string
    pages: number
    created: number
    duplicates: number
    rejected: number
    errors: string[]
  } | null
  recent: { url: string; outcome: string; reason: string | null; fetched_at: string }[]
}

export interface PartnerDashboard {
  organization: OrganizationCard
  counts: Record<string, number>
}

export interface Suggestion {
  professions: { id: string; name: string; similarity: number }[]
  skills: { id: string; name: string; similarity: number }[]
  duplicates: { id: string; title: string; organization: string; similarity: number }[]
}

export interface ImportRow {
  line: number
  title: string
  status: 'ok' | 'error' | 'duplicate'
  message: string | null
  professions: string[]
  auto_linked: boolean
  opportunity_id: string | null
}
