export type Source = {
  n: number
  section_id: string
  label: string
  title: string
  text: string
  source_url: string
  note: string
}

export type Status = 'ok' | 'asking' | 'unverified' | 'not_found' | 'no_model' | 'model_failed'

export type Message = {
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
  notes?: string[]
  cited?: number[]
  status?: Status
}

type ChatEvent =
  | { type: 'sources'; sources: Source[]; notes: string[] }
  | { type: 'token'; text: string }
  | { type: 'done'; text: string; cited: number[]; status: Status }

export type Chat = { id: string; title: string }

/** There is no login: this random id, kept in the browser, is what ties chats to a person. */
function userId() {
  let id = localStorage.getItem('user-id')
  if (!id) {
    id = crypto.randomUUID()
    localStorage.setItem('user-id', id)
  }
  return id
}

async function request(path: string, options: RequestInit = {}) {
  const headers = { 'Content-Type': 'application/json', 'X-User-Id': userId() }
  const response = await fetch(`/api${path}`, { ...options, headers }).catch(() => null)
  if (!response || response.status >= 500) throw new Error('Can’t reach the server. Try again.')
  if (!response.ok) throw new Error('The server refused this request.')
  return response
}

export const listChats = (): Promise<Chat[]> => request('/chats').then((r) => r.json())
export const loadChat = (id: string): Promise<Message[]> => request(`/chats/${id}`).then((r) => r.json())
export const deleteChat = (id: string) => request(`/chats/${id}`, { method: 'DELETE' })

/** Sends a question and calls onEvent for each server-sent event as it arrives. */
export async function ask(
  chatId: string,
  message: string,
  onEvent: (event: ChatEvent) => void,
): Promise<void> {
  const response = await request(`/chats/${chatId}`, {
    method: 'POST',
    body: JSON.stringify({ message }),
  })
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  let finished = false
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value
    const events = buffer.split('\n\n')
    buffer = events.pop()!
    for (const raw of events) {
      const event = JSON.parse(raw.replace(/^data: /, '')) as ChatEvent
      if (event.type === 'done') finished = true
      onEvent(event)
    }
  }
  if (!finished) throw new Error('The answer was cut off. Try again.')
}
