"use client";

import Link from "next/link";
import { Bell } from "lucide-react";
import { useEffect, useState } from "react";
import styles from "./notifications.module.css";

type Alert = { id: string; title: string; detail: string; href: string };
const storageKey = "business-operator-read-alerts-v1";

export function Notifications() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [read, setRead] = useState<string[]>([]);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    let active = true;
    try {
      const saved: unknown = JSON.parse(localStorage.getItem(storageKey) ?? "[]");
      if (Array.isArray(saved)) setRead(saved.filter((id): id is string => typeof id === "string"));
    } catch {}
    async function refresh() {
      try {
        const response = await fetch("/api/notifications", { cache: "no-store" });
        if (!response.ok) throw new Error();
        const alerts: Alert[] = await response.json();
        if (active) { setAlerts(alerts); setError(false); }
      } catch {
        if (active) setError(true);
      } finally {
        if (active) setReady(true);
      }
    }
    void refresh();
    const timer = setInterval(refresh, 5000);
    return () => { active = false; clearInterval(timer); };
  }, []);

  const unread = alerts.filter(alert => !read.includes(alert.id));
  function markRead(ids: string[]) {
    const next = [...new Set([...read, ...ids])];
    setRead(next);
    try { localStorage.setItem(storageKey, JSON.stringify(next)); } catch {}
  }

  return (
    <div className={styles.inbox} onKeyDown={event => {
      if (event.key === "Escape" && open) {
        setOpen(false);
        document.getElementById("notification-button")?.focus();
      }
    }}>
      <button id="notification-button" type="button" className={`icon-btn ${styles.bell}`}
        aria-label={unread.length ? `Notifications, ${unread.length} unread` : "Notifications"}
        aria-expanded={open} aria-controls="notification-panel" onClick={() => setOpen(!open)}>
        <Bell />
        {unread.length > 0 && <span className={styles.count} aria-hidden="true">{unread.length}</span>}
      </button>
      <section id="notification-panel" className={`panel ${styles.panel}`} aria-label="Notifications" hidden={!open}>
        <div className={styles.header}>
          <h2>Notifications</h2>
          {unread.length > 0 && <button type="button" onClick={() => markRead(unread.map(alert => alert.id))}>Mark all as read</button>}
        </div>
        {!ready ? <p>Loading notifications…</p> : error ? <p>Could not refresh notifications.</p> : alerts.length === 0 && <p>No notifications.</p>}
        {alerts.length > 0 && <ul className={styles.list}>
          {alerts.map(alert => <li key={alert.id}>
            <Link href={alert.href} onClick={() => { markRead([alert.id]); setOpen(false); }}>
              <strong>{alert.title}</strong>
              {!read.includes(alert.id) && <span className={styles.unread}>Unread</span>}
              <small>{alert.detail}</small>
            </Link>
          </li>)}
        </ul>}
      </section>
    </div>
  );
}
