import { useEffect, useState } from "react";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from "recharts";
import api from "../api/axios";

const COLORS = ["#6366f1", "#22c55e", "#f59e0b", "#ef4444", "#06b6d4", "#a855f7", "#ec4899", "#84cc16", "#f97316", "#14b8a6"];

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const [summaryRes, alertsRes] = await Promise.all([
          api.get("/transactions/summary/"),
          api.get("/transactions/alerts/?page=1"),
        ]);
        setSummary(summaryRes.data);
        setAlerts(alertsRes.data.results?.slice(0, 5) || []);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <div className="center-screen">Loading dashboard…</div>;
  if (!summary) return <div className="center-screen">No data yet.</div>;

  const pieData = Object.entries(summary.by_category).map(([category, value]) => ({
    name: category,
    value,
  }));

  return (
    <div>
      <h1>Dashboard</h1>
      <div className="card-grid">
        <div className="stat-card">
          <div className="stat-label">Total Income</div>
          <div className="stat-value positive">${Number(summary.total_income).toLocaleString()}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Expenses</div>
          <div className="stat-value negative">${Number(summary.total_expenses).toLocaleString()}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Net</div>
          <div className={`stat-value ${Number(summary.net) >= 0 ? "positive" : "negative"}`}>
            ${Number(summary.net).toLocaleString()}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Anomalies Flagged</div>
          <div className="stat-value warning">{summary.anomaly_count}</div>
        </div>
      </div>

      <div className="two-col">
        <div className="panel">
          <h2>Spending by category</h2>
          {pieData.length === 0 ? (
            <p className="muted">No expense data yet — add some transactions.</p>
          ) : (
            <ResponsiveContainer width="100%" height={320}>
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" outerRadius={110} label>
                  {pieData.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>

        <div className="panel">
          <h2>Recent alerts</h2>
          {alerts.length === 0 ? (
            <p className="muted">No alerts yet. The AI agent will flag unusual spending here.</p>
          ) : (
            <ul className="alert-list">
              {alerts.map((a) => (
                <li key={a.id} className={`alert-item ${a.severity}`}>
                  <div className="alert-title">{a.title}</div>
                  <div className="alert-message">{a.message}</div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
