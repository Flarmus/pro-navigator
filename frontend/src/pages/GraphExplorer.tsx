import { useQuery } from '@tanstack/react-query'
import cytoscape from 'cytoscape'
import { Loader2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { api } from '../lib/api'
import type { Network, ProfessionBrief } from '../lib/types'

const TYPE_STYLE: Record<string, { color: string; label: string; shape: cytoscape.Css.NodeShape }> = {
  profession: { color: '#100f0f', label: 'Профессия', shape: 'round-rectangle' },
  opportunity: { color: '#ff8a5b', label: 'Возможность', shape: 'ellipse' },
  organization: { color: '#3a8bef', label: 'Организация', shape: 'diamond' },
  skill: { color: '#a9a69c', label: 'Навык', shape: 'ellipse' },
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
            color: '#3b3a36',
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
        { selector: 'edge', style: { width: 1, 'line-color': '#dcd9ce', 'curve-style': 'bezier' } },
      ],
      layout: { name: 'cose', animate: false, nodeRepulsion: () => 40000, idealEdgeLength: () => 120, nodeOverlap: 20, padding: 20 },
      wheelSensitivity: 0.3,
    })
    return () => cy.destroy()
  }, [network.data])

  return (
    <div className="space-y-4">
      <header>
        <h1 className="display text-[2rem] leading-[1.1] sm:text-[2.5rem]">Граф возможностей</h1>
        <p className="muted mt-3 text-[0.9375rem] leading-relaxed">
          Как профессия связана с навыками, пробами, кружками, вузами и работодателями области.
        </p>
      </header>

      <label className="block">
        <span className="mb-1 block text-sm font-medium">Профессия</span>
        <select
          value={profession}
          onChange={(e) => setProfession(e.target.value)}
          className="field"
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

      <div className="relative h-[60vh] min-h-80 card">
        {network.isLoading && <Loader2 className="absolute inset-0 m-auto size-6 animate-spin text-slate-400" />}
        <div ref={container} className="size-full" role="img" aria-label="Граф связей выбранной профессии" />
      </div>
    </div>
  )
}
