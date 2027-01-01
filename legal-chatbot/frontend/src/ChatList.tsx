import type { Chat } from './api'

type Props = {
  chats: Chat[]
  current: string
  busy: boolean
  onNew: () => void
  onOpen: (id: string) => void
  onDelete: (id: string) => void
}

export function ChatList({ chats, current, busy, onNew, onOpen, onDelete }: Props) {
  return (
    <nav className="chats" aria-label="Saved chats">
      <h1>Legal Chatbot</h1>
      <button className="new-chat" onClick={onNew} disabled={busy}>New chat</button>
      <ul>
        {chats.map((chat) => (
          <li key={chat.id} className={chat.id === current ? 'current' : ''}>
            <button title={chat.title} onClick={() => onOpen(chat.id)} disabled={busy}>{chat.title}</button>
            <button className="delete" aria-label={`Delete chat: ${chat.title}`}
              onClick={() => onDelete(chat.id)} disabled={busy}>
              Delete
            </button>
          </li>
        ))}
      </ul>
    </nav>
  )
}
