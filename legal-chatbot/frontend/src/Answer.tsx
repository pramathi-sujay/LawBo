import { ChevronDown, ExternalLink, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import Markdown from 'react-markdown'
import type { Message, Source } from './api'

const WARNINGS: Partial<Record<NonNullable<Message['status']>, string>> = {
  unverified: 'Some of this answer isn’t tied to a source. Check it against the sections listed.',
  model_failed: 'The explanation could not be finished.',
}

/** Turns [1] and [1, 2] into links that the Markdown renderer hands to us below. */
const linkCitations = (text: string) =>
  text.replace(/\[(\d+(?:\s*,\s*\d+)*)\](?!\()/g, (_, list: string) =>
    list.split(',').map((n) => `[${n.trim()}](#cite-${n.trim()})`).join(' '),
  )

type Props = { message: Message; streaming: boolean }

export function Answer({ message, streaming }: Props) {
  const [open, setOpen] = useState<number | null>(null)
  const toggle = (n: number) => setOpen(open === n ? null : n)
  const sources = message.sources ?? []
  const cited = new Set(message.cited)
  // Once an answer is finished, show only what it relied on.
  const shown = cited.size ? sources.filter((s) => cited.has(s.n)) : sources
  const warning = message.status && WARNINGS[message.status]

  return (
    <article className="turn">
      <div className="answer">
        {message.status !== 'not_found' &&
          message.notes?.map((note) => <p className="note" key={note}>{note}</p>)}
        {message.content ? (
          <Markdown
            components={{
              a: ({ href, children }) => {
                const n = Number(href?.match(/^#cite-(\d+)$/)?.[1])
                if (!n) return <a href={href} target="_blank" rel="noreferrer">{children}</a>
                const source = sources.find((s) => s.n === n)
                if (!source) return null
                return (
                  <button className={open === n ? 'cite open' : 'cite'} title={source.label} aria-label={`Source ${n}: ${source.label}`}
                    onClick={() => toggle(n)}>
                    {n}
                  </button>
                )
              },
            }}
          >
            {linkCitations(message.content)}
          </Markdown>
        ) : (
          streaming && (
            <p className="waiting" role="status">
              {sources.length ? `Reading ${sources.length} sections…` : 'Looking into your question…'}
            </p>
          )
        )}
        {warning && <p className="warning"><TriangleAlert size={18} aria-hidden /> {warning}</p>}
      </div>
      {shown.length > 0 && (
        <aside className="sources" aria-label="Sources">
          <h3>{cited.size ? 'The law behind this answer' : 'Closest sections'}</h3>
          {shown.map((source) => (
            <SourceNote key={source.n} source={source} open={open === source.n}
              onToggle={() => toggle(source.n)} />
          ))}
        </aside>
      )}
    </article>
  )
}

function SourceNote({ source, open, onToggle }: { source: Source; open: boolean; onToggle: () => void }) {
  return (
    <section className={open ? 'source open' : 'source'}>
      <button className="source-head" aria-expanded={open} onClick={onToggle}>
        <span className="source-n">{source.n}</span>
        <span className="source-name">
          <strong>{source.title}</strong>
          {source.label}
        </span>
        <ChevronDown className="chevron" size={18} aria-hidden />
      </button>
      {open && (
        <div className="source-body">
          <p className="statute">{source.text}</p>
          <a href={source.source_url} target="_blank" rel="noreferrer">Open the official PDF <ExternalLink size={15} aria-hidden /></a>
        </div>
      )}
    </section>
  )
}
