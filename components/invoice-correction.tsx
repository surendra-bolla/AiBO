"use client";

import { FormEvent, useState } from "react";

export function InvoiceCorrection({ id, warning, onSaved }: {
  id: number;
  warning: string;
  onSaved: () => Promise<unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const fields = [
    { match: /due date/i, name: "due_date", label: "Due date", type: "date" },
    { match: /invoice number/i, name: "invoice_number", label: "Invoice number", type: "text" },
    { match: /gross amount/i, name: "gross_amount", label: "Correct gross amount (EUR)", type: "number" },
  ].filter(field => field.match.test(warning));
  if (!fields.length) return null;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const form = new FormData(event.currentTarget);
      const response = await fetch(`/api/documents/${id}/invoice-correction`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.fromEntries(form)),
      });
      if (!response.ok) {
        const result = await response.json().catch(() => ({}));
        throw new Error(typeof result.detail === "string" ? result.detail : "Check the value and try again.");
      }
      await onSaved();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not save the correction.");
    } finally {
      setBusy(false);
    }
  }

  return <details className="invoice-correction">
    <summary>Fill in correction</summary>
    <form onSubmit={save}>
      {fields.map(field => <label key={field.name}>
        {field.label}
        <input name={field.name} required maxLength={80} type={field.type}
          min={field.type === "number" ? "0.01" : undefined}
          step={field.type === "number" ? "0.01" : undefined} />
      </label>)}
      {error && <p role="alert" className="row-note">{error}</p>}
      <button className="button primary" disabled={busy}>{busy ? "Saving…" : "Save and import"}</button>
    </form>
  </details>;
}
