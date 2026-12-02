import { useQuery } from '@tanstack/react-query'
import cytoscape from 'cytoscape'
import { Loader2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { api } from '../lib/api'
import type { Network, ProfessionBrief } from '../lib/types'

const TYPE_STYLE: Record<string, { color: string; label: string; shape: cytoscape.Css.NodeShape }> = {
  profession: { color: '#0f766e', label: 'Профессия', shape: 'round-rectangle' },
  opportunity: { color: '#f59e0b', label: 'Возможность', shape: 'ellipse' },
  organization: { color: '#6366f1', label: 'Организация', shape: 'diamond' },
  skill: { color: '#94a3b8', label: 'Навык', shape: 'ellipse' },
}

export default function GraphExplorer() {
  const [profession, setProfession] = useState('npp_engineer')
  const container = useRef<HTMLDivElement>(null)

  const professions = useQuery({
    queryKey: ['professions'],
    queryFn: () => api<ProfessionBrief[]>('/graph/professions'),
  })
  const network = useQuery({
    queryKey: ['network', profession],
    queryFn: () => api<Network>(`/graph/network?profession=${profession}`),
  })

  useEffect(() => {
    if (!container.current || !network.data) return
    const cy = cytoscape({
      container: container.current,
      elements: [
        ...network.data.nodes.map((n) => ({ data: { id: n.id, label: n.label, type: n.type } })),
        ...network.data.edges.map((e, i) => ({ data: { id: `e${i}`, source: e.source, target: e.target } })),
      ],
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            'font-size': 9,
            'text-wrap': 'wrap',
            'text-max-width': '110px',
            'text-background-color': '#ffffff',
            'text-background-opacity': 0.85,
            'text-background-padding': '1px',
            'text-valign': 'bottom',
            'text-margin-y': 4,
            color: '#334155',
            width: 18,
            height: 18,
          },
        },
        ...Object.entries(TYPE_STYLE).map(([type, s]) => ({
          selector: `node[type = "${type}"]`,
          style: { 'background-color': s.color, shape: s.shape },
        })),
        {
          selector: 'node[type = "profession"]',
          style: { width: 34, height: 34, 'font-size': 12, 'font-weight': 'bold' },
        },
        { selector: 'edge', style: { width: 1, 'line-color': '#cbd5e1', 'curve-style': 'bezier' } },
      ],
      layout: { name: 'cose', animate: false, nodeRepulsion: () => 40000, idealEdgeLength: () => 120, nodeOverlap: 20, padding: 20 },
      wheelSensitivity: 0.3,
    })
    return () => cy.destroy()
  }, [network.data])

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold">Граф возможностей</h1>
        <p className="mt-1 text-sm text-slate-500">
          Как профессия связана с навыками, пробами, кружками, вузами и работодателями области.
        </p>
      </header>

      <label className="block">
        <span className="mb-1 block text-sm font-medium">Профессия</span>
        <select
          value={profession}
          onChange={(e) => setProfession(e.target.value)}
          className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 dark:border-slate-700 dark:bg-slate-900"
        >
          {professions.data?.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </label>

      <ul className="flex flex-wrap gap-3 text-xs" aria-label="Обозначения">
        {Object.values(TYPE_STYLE).map((s) => (
          <li key={s.label} className="flex items-center gap-1.5">
            <span className="size-3 rounded-full" style={{ background: s.color }} />
            {s.label}
          </li>
        ))}
      </ul>

      <div className="relative h-[60vh] min-h-80 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-50">
        {network.isLoading && <Loader2 className="absolute inset-0 m-auto size-6 animate-spin text-brand-700" />}
        <div ref={container} className="size-full" role="img" aria-label="Граф связей выбранной профессии" />
      </div>
    </div>
  )
}
