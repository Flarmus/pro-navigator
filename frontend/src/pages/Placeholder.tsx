import { Hammer } from 'lucide-react'

export default function Placeholder({ title, stage }: { title: string; stage: string }) {
  return (
    <section className="rounded-2xl border border-dashed border-slate-300 p-6 text-center dark:border-slate-700">
      <Hammer className="mx-auto mb-3 size-8 text-slate-400" aria-hidden />
      <h1 className="text-lg font-semibold">{title}</h1>
      <p className="mt-1 text-sm text-slate-500">Появится на этапе {stage}.</p>
    </section>
  )
}
