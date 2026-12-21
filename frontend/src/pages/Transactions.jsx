import { useEffect, useState } from "react";
import api from "../api/axios";

const CATEGORIES = [
  "groceries", "rent", "utilities", "transport", "dining", "entertainment",
  "shopping", "health", "travel", "subscriptions", "income", "transfer",
  "education", "insurance", "other",
];

const emptyForm = { date: new Date().toISOString().slice(0, 10), merchant: "", description: "", amount: "", category: "" };

export default function Transactions() {
  const [transactions, setTransactions] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [submitting, setSubmitting] = useState(false);
  const [filterCategory, setFilterCategory] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const loadTransactions = async () => {
    setLoading(true);
    try {
      const params = {};
      if (filterCategory) params.category = filterCategory;
      if (search) params.search = search;
      const { data } = await api.get("/transactions/", { params });
      setTransactions(data.results || data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTransactions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filterCategory]);

  const handleSearch = (e) => {
    e.preventDefault();
    loadTransactions();
  };

  const update = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = { ...form, amount: parseFloat(form.amount) };
      if (!payload.category) delete payload.category;
      await api.post("/transactions/", payload);
      setForm(emptyForm);
      loadTransactions();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <h1>Transactions</h1>

      <div className="panel">
        <h2>Add a transaction</h2>
        <p className="muted">Leave category blank to let the AI agent auto-categorize it.</p>
        <form className="inline-form" onSubmit={handleSubmit}>
          <input type="date" value={form.date} onChange={update("date")} required />
          <input placeholder="Merchant (e.g. Starbucks)" value={form.merchant} onChange={update("merchant")} required />
          <input placeholder="Description (optional)" value={form.description} onChange={update("description")} />
          <input type="number" step="0.01" placeholder="Amount (negative = expense)" value={form.amount} onChange={update("amount")} required />
          <select value={form.category} onChange={update("category")}>
            <option value="">Auto-categorize (AI)</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <button className="btn-primary" type="submit" disabled={submitting}>
            {submitting ? "Saving…" : "Add"}
          </button>
        </form>
      </div>

      <div className="panel">
        <div className="filter-row">
          <form onSubmit={handleSearch} className="inline-form">
            <input placeholder="Search merchant/description" value={search} onChange={(e) => setSearch(e.target.value)} />
            <button className="btn-ghost" type="submit">Search</button>
          </form>
          <select value={filterCategory} onChange={(e) => setFilterCategory(e.target.value)}>
            <option value="">All categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>

        {loading ? (
          <p className="muted">Loading…</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Merchant</th>
                <th>Category</th>
                <th>Amount</th>
                <th>Anomaly</th>
              </tr>
            </thead>
            <tbody>
              {transactions.map((t) => (
                <tr key={t.id} className={t.is_anomaly ? "anomaly-row" : ""}>
                  <td>{t.date}</td>
                  <td>
                    {t.merchant}
                    {t.description && <div className="muted small">{t.description}</div>}
                  </td>
                  <td>
                    <span className="badge">{t.category_display}</span>
                    <span className="muted small"> · {t.category_source}</span>
                  </td>
                  <td className={Number(t.amount) < 0 ? "negative" : "positive"}>
                    {Number(t.amount) < 0 ? "-" : "+"}${Math.abs(Number(t.amount)).toFixed(2)}
                  </td>
                  <td>{t.is_anomaly ? <span className="badge warning">⚠ flagged</span> : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
