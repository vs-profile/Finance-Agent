import { useEffect, useState } from "react";
import api from "../api/axios";

const CATEGORIES = [
  "groceries", "rent", "utilities", "transport", "dining", "entertainment",
  "shopping", "health", "travel", "subscriptions", "transfer", "education", "insurance", "other",
];

export default function Budgets() {
  const [budgets, setBudgets] = useState([]);
  const [category, setCategory] = useState(CATEGORIES[0]);
  const [limit, setLimit] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/budgets/");
      setBudgets(data.results || data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    await api.post("/budgets/", { category, monthly_limit: parseFloat(limit) });
    setLimit("");
    load();
  };

  const handleDelete = async (id) => {
    await api.delete(`/budgets/${id}/`);
    load();
  };

  return (
    <div>
      <h1>Budgets</h1>

      <div className="panel">
        <h2>Set a monthly budget</h2>
        <form className="inline-form" onSubmit={handleSubmit}>
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <input type="number" step="0.01" placeholder="Monthly limit" value={limit} onChange={(e) => setLimit(e.target.value)} required />
          <button className="btn-primary" type="submit">Save budget</button>
        </form>
      </div>

      <div className="panel">
        {loading ? (
          <p className="muted">Loading…</p>
        ) : budgets.length === 0 ? (
          <p className="muted">No budgets set yet.</p>
        ) : (
          <div className="budget-grid">
            {budgets.map((b) => {
              const pct = Math.min(b.percent_used, 100);
              const over = b.percent_used > 100;
              return (
                <div key={b.id} className="budget-card">
                  <div className="budget-header">
                    <strong>{b.category_display}</strong>
                    <button className="btn-ghost small" onClick={() => handleDelete(b.id)}>Remove</button>
                  </div>
                  <div className="progress-bar">
                    <div className={`progress-fill ${over ? "over" : ""}`} style={{ width: `${pct}%` }} />
                  </div>
                  <div className="budget-meta">
                    ${b.spent.toFixed(2)} / ${Number(b.monthly_limit).toFixed(2)} ({b.percent_used}%)
                    {over && <span className="over-label"> · over budget</span>}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
