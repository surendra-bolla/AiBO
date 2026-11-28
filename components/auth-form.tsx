"use client";

import Link from "next/link";
import { BrandMark } from "./brand-mark";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import styles from "./auth-form.module.css";

export default function AuthForm({ signup }: { signup: boolean }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await fetch(signup ? "/api/auth/sign-up" : "/api/auth/sign-in", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.fromEntries(new FormData(event.currentTarget))),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(typeof payload.detail === "string" ? payload.detail : "Check your details and try again.");
      }
      router.replace("/");
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className={styles.screen}>
      <section className={`panel ${styles.card}`} aria-labelledby="auth-title">
        <div className={styles.brand}><BrandMark /> AiBO</div>
        <h1 id="auth-title">{signup ? "Create your workspace" : "Sign in"}</h1>
        {signup && <p>Use the owner credentials configured for this installation to create its first workspace.</p>}
        <form onSubmit={submit}>
          {signup && <>
            <label>Company name<input name="company" autoComplete="organization" required maxLength={160} /></label>
            <label>Your name<input name="name" autoComplete="name" required maxLength={120} /></label>
            <label>Email<input name="email" type="email" autoComplete="email" required maxLength={200} /></label>
          </>}
          <label>Username<input name="username" autoComplete="username" defaultValue="owner" required maxLength={80} /></label>
          <label>Password<input name="password" type="password" autoComplete="current-password" required maxLength={512} /></label>
          {error && <div className="error" role="alert">{error}</div>}
          <button className="button primary" disabled={busy}>{busy ? "Please wait…" : signup ? "Create workspace" : "Sign in"}</button>
        </form>
        <p className={styles.switch}>
          {signup ? "Already have a workspace? " : "Setting up a fresh workspace? "}
          <Link href={signup ? "/sign-in" : "/sign-up"}>{signup ? "Sign in" : "Sign up"}</Link>
        </p>
      </section>
    </main>
  );
}
