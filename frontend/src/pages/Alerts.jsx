import { useEffect, useState } from "react";
import api from "../api/axios";

export default function Alerts() {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/transactions/alerts/");
      setAlerts(data.results || data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const markRead = async (id) => {
    await api.patch(`/transactions/alerts/${id}/`, { is_read: true });
    load();
  };

  const rerun = async () => {
    setLoading(true);
    await api.post("/transactions/rerun_anomaly_detection/");
    load();
  };

  return (
    <div>
      <div className="chat-header">
        <h1>Alerts</h1>
        <button className="btn-ghost small" onClick={rerun}>Re-run anomaly detection</button>
      </div>

      {loading ? (
        <p className="muted">Loading…</p>
      ) : alerts.length === 0 ? (
        <p className="muted">No alerts. Add more transactions to let the AI agent detect anomalies.</p>
      ) : (
        <ul className="alert-list full">
          {alerts.map((a) => (
            <li key={a.id} className={`alert-item ${a.severity} ${a.is_read ? "read" : ""}`}>
              <div className="alert-header">
                <span className="alert-title">{a.title}</span>
                {!a.is_read && (
                  <button className="btn-ghost small" onClick={() => markRead(a.id)}>Mark read</button>
                )}
              </div>
              <div className="alert-message">{a.message}</div>
              <div className="muted small">{new Date(a.created_at).toLocaleString()}</div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
