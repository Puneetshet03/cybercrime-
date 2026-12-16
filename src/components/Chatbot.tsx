import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bot,
  MessageSquare,
  RotateCcw,
  Send,
  Sparkles,
  User,
  X,
} from 'lucide-react';
import { apiService } from '../services/api';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  quickLinks?: { label: string; to: string }[];
  followUps?: string[];
}

const STARTER_QUESTIONS = [
  'Top 5 high-risk states?',
  'How do I stop & report UPI fraud?',
  'Problems & solutions for Maharashtra',
  'Forecast Karnataka for 6 months',
];

const INITIAL_MESSAGE: ChatMessage = {
  id: 'welcome',
  role: 'assistant',
  text:
    'Hello! Ask me any question about Indian state cybercrime risks, forecasts, NCRB complaint categories, prevention solutions, or how to report an incident.',
  followUps: STARTER_QUESTIONS,
};

function renderFormattedText(text: string) {
  return text.split('\n').map((line, lineIdx) => {
    const parts = line.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
    return (
      <p key={lineIdx} className="chatbot-line">
        {parts.map((part, i) => {
          if (part.startsWith('**') && part.endsWith('**')) {
            return <strong key={i}>{part.slice(2, -2)}</strong>;
          }
          if (part.startsWith('*') && part.endsWith('*')) {
            return <em key={i}>{part.slice(1, -1)}</em>;
          }
          return <span key={i}>{part}</span>;
        })}
      </p>
    );
  });
}

export default function Chatbot() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([INITIAL_MESSAGE]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [providerLabel, setProviderLabel] = useState('Local ML (RF / XGBoost) + Dataset');
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
    apiService
      .chatStatus()
      .then((status) => {
        if (status?.ai_provider) setProviderLabel(status.ai_provider);
      })
      .catch(() => {});
  }, [open]);

  useEffect(() => {
    if (open) {
      endRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, busy]);

  async function ask(questionText?: string) {
    const q = (questionText ?? input).trim();
    if (!q || busy) return;

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      text: q,
    };

    const nextMessages = [...messages, userMsg];
    setMessages(nextMessages);
    if (!questionText) setInput('');
    setBusy(true);

    try {
      const historyPayload = nextMessages
        .filter((m) => m.id !== 'welcome')
        .slice(-8)
        .map((m) => ({ role: m.role, text: m.text }));
      const res = await apiService.chat(q, historyPayload);
      if (res.ai_provider) {
        setProviderLabel(res.ai_provider);
      }
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          text: res.answer,
          quickLinks: res.quick_links,
          followUps: res.follow_ups,
        },
      ]);
    } catch (err) {
      const detail = err instanceof Error ? err.message : 'Unable to reach assistant service.';
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: 'assistant',
          text:
            `I couldn't reach the live backend API (${detail}). If this is an emergency cyber fraud, call **1930** or file at **https://cybercrime.gov.in** immediately.`,
          followUps: STARTER_QUESTIONS.slice(0, 2),
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  function resetChat() {
    setMessages([INITIAL_MESSAGE]);
    setInput('');
  }

  return (
    <div className="chatbot-root">
      {open && (
        <section className="chatbot-panel" aria-label="CyberForecast AI Assistant">
          <header className="chatbot-header">
            <div className="chatbot-title">
              <span className="chatbot-avatar">
                <Bot size={18} />
              </span>
              <div>
                <b>CyberForecast Assistant</b>
                <small>
                  <span className="pulse-dot" /> {providerLabel}
                </small>
              </div>
            </div>
            <div className="chatbot-actions">
              <button
                type="button"
                className="chatbot-icon-btn"
                onClick={resetChat}
                title="Reset conversation"
                aria-label="Reset conversation"
              >
                <RotateCcw size={15} />
              </button>
              <button
                type="button"
                className="chatbot-icon-btn"
                onClick={() => setOpen(false)}
                title="Close assistant"
                aria-label="Close assistant"
              >
                <X size={16} />
              </button>
            </div>
          </header>

          <div className="chatbot-messages">
            {messages.map((msg, idx) => {
              const isLatest = idx === messages.length - 1;
              return (
                <div key={msg.id} className={`chatbot-msg ${msg.role}`}>
                  <span className="chatbot-msg-badge">
                    {msg.role === 'assistant' ? <Sparkles size={13} /> : <User size={13} />}
                  </span>
                  <div className="chatbot-bubble">
                    {renderFormattedText(msg.text)}
                    {msg.quickLinks && msg.quickLinks.length > 0 && (
                      <div className="chatbot-links">
                        {msg.quickLinks.map((lnk) => (
                          <Link key={lnk.to + lnk.label} to={lnk.to} onClick={() => setOpen(false)}>
                            {lnk.label} →
                          </Link>
                        ))}
                      </div>
                    )}
                    {isLatest && msg.followUps && msg.followUps.length > 0 && !busy && (
                      <div className="chatbot-chips">
                        {msg.followUps.map((chip) => (
                          <button
                            type="button"
                            key={chip}
                            onClick={() => ask(chip)}
                          >
                            {chip}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
            {busy && (
              <div className="chatbot-msg assistant">
                <span className="chatbot-msg-badge">
                  <Sparkles size={13} />
                </span>
                <div className="chatbot-bubble muted">Analyzing live cybercrime intelligence…</div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          <form
            className="chatbot-input"
            onSubmit={(e) => {
              e.preventDefault();
              ask();
            }}
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about any state, fraud, forecast, or solution..."
              disabled={busy}
            />
            <button type="submit" disabled={busy || !input.trim()} aria-label="Send message">
              <Send size={16} />
            </button>
          </form>
        </section>
      )}

      <button
        type="button"
        className="chatbot-fab"
        onClick={() => setOpen((v) => !v)}
        aria-label={open ? 'Close AI Assistant' : 'Open AI Assistant'}
      >
        {open ? <X size={20} /> : <MessageSquare size={20} />}
        <span>{open ? 'Close chat' : 'Ask AI Assistant'}</span>
      </button>
    </div>
  );
}
