import { useEffect, useRef, useState } from "react";
import api from "../api/axios";

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const bottomRef = useRef(null);

  const loadHistory = async () => {
    const { data } = await api.get("/chat/history/");
    setMessages(data.results || data);
  };

  useEffect(() => {
    loadHistory();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    const q = question;
    setQuestion("");
    setMessages((prev) => [...prev, { id: `tmp-${Date.now()}`, role: "user", content: q }]);
    setSending(true);
    try {
      const { data } = await api.post("/chat/ask/", { question: q });
      setMessages((prev) => [...prev, data.message]);
    } finally {
      setSending(false);
    }
  };

  const handleClear = async () => {
    await api.delete("/chat/clear/");
    setMessages([]);
  };

  const suggestions = [
    "How much did I spend this month?",
    "Show me my recent anomalies",
    "What are my current budgets?",
    "How much did I spend on dining?",
  ];

  return (
    <div className="chat-page">
      <div className="chat-header">
        <h1>Ask AI about your finances</h1>
        <button className="btn-ghost small" onClick={handleClear}>Clear chat</button>
      </div>

      <div className="chat-window">
        {messages.length === 0 && (
          <div className="chat-empty">
            <p className="muted">Ask a question about your spending, income, budgets, or anomalies.</p>
            <div className="suggestions">
              {suggestions.map((s) => (
                <button key={s} className="suggestion-chip" onClick={() => setQuestion(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`chat-bubble ${m.role}`}>
            {m.content}
          </div>
        ))}
        {sending && <div className="chat-bubble assistant typing">Thinking…</div>}
        <div ref={bottomRef} />
      </div>

      <form className="chat-input-row" onSubmit={handleSubmit}>
        <input
          placeholder="e.g. How much did I spend on shopping last month?"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button className="btn-primary" type="submit" disabled={sending}>Send</button>
      </form>
    </div>
  );
}
