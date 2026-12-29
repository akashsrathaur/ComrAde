import React, { useRef, useEffect, useState } from 'react'

interface Message {
  role: 'user' | 'assistant' | 'system'
  content: string
  timestamp: number
}

interface ChatWindowProps {
  messages: Message[]
  onSendMessage: (content: string, mode: string) => Promise<void>
  expanded: boolean
  state: 'SLEEPING' | 'LISTENING' | 'THINKING' | 'SPEAKING'
}

const ChatWindow: React.FC<ChatWindowProps> = ({ messages, onSendMessage, expanded, state }) => {
  const [mode, setMode] = useState('chat')
  const [input, setInput] = useState('')
  const [isSending, setIsSending] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, expanded])

  useEffect(() => {
    textareaRef.current?.focus()
  }, [])

  useEffect(() => {
    if (!expanded) setMode('chat')
  }, [expanded])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || isSending) return

    const content = input.trim()
    setInput('')
    setIsSending(true)
    
    try {
      await onSendMessage(content, mode)
    } finally {
      setIsSending(false)
      // Refocus after sending
      setTimeout(() => textareaRef.current?.focus(), 100)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      handleSubmit(e)
    }
  }

  const formatTime = (timestamp: number) => {
    return new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  return (
    <div className="chat-window" role="dialog" aria-label="ComrAde Chat">
      {expanded && <>
      <header className="chat-header">
        <span>Conversation</span>
        <select className="edit-mode" aria-label="Chat or TextEdit selection" value={mode}
          disabled={state !== 'SLEEPING'} onChange={e => setMode(e.target.value)}>
          <option value="chat">Chat</option>
          <option value="ask">TextEdit · Ask</option>
          <option value="guide">TextEdit · Guide</option>
          <option value="act">TextEdit · Act</option>
        </select>
      </header>

      {mode !== 'chat' && <div className="edit-hint">Select text in a new, unsaved TextEdit document. {mode === 'act' ? 'Review and approve before replacement.' : 'Read only.'}</div>}
      <div className="chat-messages">
        {messages.length === 0 && mode === 'chat' && (
          <div style={{ 
            textAlign: 'center', 
            color: 'rgba(255,255,255,0.4)', 
            padding: '40px 20px',
            fontSize: '14px'
          }}>
            Your conversation will appear here.
          </div>
        )}
        
        {messages.map((msg, index) => (
          <div key={index} className={`message ${msg.role}`}>
            <div className="message-content">
              {msg.content}
            </div>
            <div style={{ 
              fontSize: '10px', 
              color: 'rgba(255,255,255,0.3)', 
              marginTop: '4px',
              padding: `0 ${msg.role === 'user' ? '0 16px 0 0' : '0 0 0 16px'}`,
              textAlign: msg.role === 'user' ? 'right' : 'left'
            }}>
              {formatTime(msg.timestamp)}
            </div>
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      </>}
      <form className="chat-input-area" onSubmit={handleSubmit}>
        <div className="chat-input-wrapper">
          <textarea
            ref={textareaRef}
            className="chat-input"
            placeholder={state === 'LISTENING' ? 'Listening...' : state === 'THINKING' ? 'Thinking...' : 'Message ComrAde…'}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isSending || state !== 'SLEEPING'}
            rows={1}
            style={{
              resize: 'none',
              minHeight: '44px',
              maxHeight: '120px',
              fontFamily: 'inherit',
              lineHeight: '1.5'
            }}
            aria-label="Message input"
          />
          <button 
            type="submit" 
            className="chat-send" 
            disabled={!input.trim() || isSending || state !== 'SLEEPING'}
            aria-label="Send message"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <line x1="22" y1="2" x2="11" y2="13"></line>
              <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
            </svg>
          </button>
        </div>
      </form>
    </div>
  )
}

export default ChatWindow