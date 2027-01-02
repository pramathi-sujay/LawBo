import { Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import type { Chat } from './api'
import { ThemeSwitch } from './ThemeSwitch'

type Props = {
  chats: Chat[]
  current: string
  busy: boolean
  onNew: () => void
  onOpen: (id: string) => void
  onDelete: (id: string) => void
}

export function ChatList({ chats, current, busy, onNew, onOpen, onDelete }: Props) {
  // Deleting can't be undone, so the first click only asks.
  const [confirming, setConfirming] = useState('')

  return (
    <nav className="chats" aria-label="Saved chats">
      <img className="logo" src="/logo.svg" alt="LawBo" />
      <button className="new-chat" onClick={onNew} disabled={busy}>
        <Plus size={18} aria-hidden /> New chat
      </button>
      <ul>
        {chats.map((chat) => (
          <li key={chat.id} className={chat.id === current ? 'current' : ''}>
            <button className="chat-title" title={chat.title} disabled={busy}
              aria-current={chat.id === current} onClick={() => onOpen(chat.id)}>
              {chat.title}
            </button>
            {confirming === chat.id ? (
              <button className="confirm" autoFocus disabled={busy} onBlur={() => setConfirming('')}
                onClick={() => onDelete(chat.id)}>
                Delete?
              </button>
            ) : (
              <button className="trash" aria-label={`Delete chat: ${chat.title}`} disabled={busy}
                onClick={() => setConfirming(chat.id)}>
                <Trash2 size={16} aria-hidden />
              </button>
            )}
          </li>
        ))}
      </ul>
      <ThemeSwitch />
    </nav>
  )
}
