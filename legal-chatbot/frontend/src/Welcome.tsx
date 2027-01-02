const SUGGESTIONS = [
  'The police refused to register my FIR. What can I do?',
  'I was given a cheque and it bounced. How do I get my money?',
  'My husband hits me. What protection can I get?',
  'What is IPC 420 called now?',
]

export function Welcome({ busy, onAsk }: { busy: boolean; onAsk: (question: string) => void }) {
  return (
    <div className="welcome">
      <h1>Tell LawBo what happened.</h1>
      <p>It explains your rights in plain words and <mark>shows you the exact section</mark> of Indian law.</p>
      <img className="scales" src="/scales.svg" alt="" />
      <h2>You could ask</h2>
      <ul className="suggestions">
        {SUGGESTIONS.map((question) => (
          <li key={question}>
            <button onClick={() => onAsk(question)} disabled={busy}>{question}</button>
          </li>
        ))}
      </ul>
    </div>
  )
}
