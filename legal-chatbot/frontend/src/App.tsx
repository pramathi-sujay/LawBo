import { type FormEvent, useEffect, useRef, useState } from 'react'
import { Answer } from './Answer'
import { ask, type Chat, deleteChat, listChats, loadChat, type Message } from './api'
import { ChatList } from './ChatList'

const EXAMPLES = [
  'The police refused to register my FIR. What can I do?',
  'I was given a cheque and it bounced. How do I get my money?',
  'My husband hits me. What protection can I get?',
  'What is IPC 420 called now?',
]

export default function App() {
  const [chats, setChats] = useState<Chat[]>([])
  const [chatId, setChatId] = useState(() => crypto.randomUUID() as string)
  const [messages, setMessages] = useState<Message[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const input = useRef<HTMLTextAreaElement>(null)
  const lastQuestion = useRef<HTMLHeadingElement>(null)

  const showError = (problem: unknown) => setError((problem as Error).message)
  const refreshChats = () => listChats().then(setChats).catch(showError)

  useEffect(() => {
    refreshChats()
  }, [])

  // When a question is sent, bring it to the top so the answer has room to appear.
  useEffect(() => {
    if (busy) lastQuestion.current?.scrollIntoView({ block: 'start' })
  }, [busy])

  function newChat() {
    setChatId(crypto.randomUUID())
    setMessages([])
    setError('')
    input.current?.focus()
  }

  async function openChat(id: string) {
    setError('')
    setBusy(true)
    try {
      setMessages(await loadChat(id))
      setChatId(id)
    } catch (problem) {
      showError(problem)
    } finally {
      setBusy(false)
    }
  }

  async function removeChat(id: string) {
    try {
      await deleteChat(id)
      if (id === chatId) newChat()
      await refreshChats()
    } catch (problem) {
      showError(problem)
    }
  }

  async function send(text: string) {
    const question = text.trim()
    if (question.length < 2 || busy) return
    const before = messages
    setDraft('')
    setError('')
    setBusy(true)
    setMessages([...before, { role: 'user', content: question }, { role: 'assistant', content: '' }])

    const updateAnswer = (change: (answer: Message) => Message) =>
      setMessages((all) => [...all.slice(0, -1), change(all[all.length - 1])])
    try {
      await ask(chatId, question, (event) => {
        if (event.type === 'sources') updateAnswer((m) => ({ ...m, sources: event.sources, notes: event.notes }))
        if (event.type === 'token') updateAnswer((m) => ({ ...m, content: m.content + event.text }))
        if (event.type === 'done') updateAnswer((m) => ({ ...m, cited: event.cited, status: event.status }))
      })
      refreshChats()
    } catch (problem) {
      // Put the question back in the box so it isn't lost.
      setMessages(before)
      setDraft(question)
      showError(problem)
    } finally {
      setBusy(false)
      input.current?.focus()
    }
  }

  const last = messages.length - 1
  return (
    <div className="page">
      <ChatList chats={chats} current={chatId} busy={busy} onNew={newChat} onOpen={openChat} onDelete={removeChat} />

      <div className="conversation">
        <main>
          {messages.length === 0 && (
            <div className="empty">
              <h2>Ask about Indian law. Read the section it comes from.</h2>
              <ul>
                {EXAMPLES.map((example) => (
                  <li key={example}>
                    <button onClick={() => send(example)} disabled={busy}>{example}</button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {messages.map((message, i) =>
            message.role === 'user' ? (
              <h2 className="question" key={`${chatId}-${i}`} ref={i === last - 1 ? lastQuestion : undefined}>
                {message.content}
              </h2>
            ) : (
              <Answer key={`${chatId}-${i}`} message={message} streaming={busy && i === last} />
            ),
          )}
        </main>

        <form
          onSubmit={(event: FormEvent) => {
            event.preventDefault()
            send(draft)
          }}
        >
          {error && <p className="error" role="alert">{error}</p>}
          <div className="ask">
            <textarea
              ref={input} value={draft} rows={1} maxLength={2000} aria-label="Your question"
              placeholder="Describe what happened, or name a section"
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault()
                  send(draft)
                }
              }}
            />
            <button type="submit" disabled={busy || draft.trim().length < 2}>{busy ? 'Answering…' : 'Ask'}</button>
          </div>
          <p className="disclaimer">
            General information, not legal advice. Free legal aid: 15100. Emergency: 112. Women’s helpline: 181.
          </p>
        </form>
      </div>
    </div>
  )
}
