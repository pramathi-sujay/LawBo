import { ArrowUp, Menu } from 'lucide-react'
import { type FormEvent, useEffect, useRef, useState } from 'react'
import { Answer } from './Answer'
import { ask, type Chat, deleteChat, listChats, loadChat, type Message } from './api'
import { ChatList } from './ChatList'
import { Welcome } from './Welcome'

export default function App() {
  const [chats, setChats] = useState<Chat[]>([])
  const [chatId, setChatId] = useState(() => crypto.randomUUID() as string)
  const [messages, setMessages] = useState<Message[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [menuOpen, setMenuOpen] = useState(false) // only matters on small screens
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
    setMenuOpen(false)
    input.current?.focus()
  }

  async function openChat(id: string) {
    setError('')
    setBusy(true)
    try {
      setMessages(await loadChat(id))
      setChatId(id)
      setMenuOpen(false)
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
    <div className={menuOpen ? 'page menu-open' : 'page'}
      onKeyDown={(event) => event.key === 'Escape' && setMenuOpen(false)}>
      <ChatList chats={chats} current={chatId} busy={busy} onNew={newChat} onOpen={openChat} onDelete={removeChat} />
      <button className="backdrop" aria-label="Close saved chats" onClick={() => setMenuOpen(false)} />

      <div className="conversation">
        <header className="topbar">
          <button aria-label="Open saved chats" aria-expanded={menuOpen} onClick={() => setMenuOpen(true)}>
            <Menu size={22} aria-hidden />
          </button>
          <img className="logo" src="/logo.svg" alt="LawBo" />
        </header>

        <main>
          {messages.length === 0 && <Welcome busy={busy} onAsk={send} />}
          {messages.map((message, i) =>
            message.role === 'user' ? (
              <h2 className="question" key={`${chatId}-${i}`} ref={i === last - 1 ? lastQuestion : undefined}>
                <span>{message.content}</span>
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
              placeholder="Describe what happened"
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault()
                  send(draft)
                }
              }}
            />
            <button type="submit" aria-label="Ask" disabled={busy || draft.trim().length < 2}>
              <ArrowUp size={20} aria-hidden />
            </button>
          </div>
          <p className="disclaimer">
            General information, not legal advice. Emergency <b>112</b>, women’s helpline <b>181</b>, free legal
            aid <b>15100</b>.
          </p>
        </form>
      </div>
    </div>
  )
}
