"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Brand } from "@/features/auth/components/brand";
import type { AuthError } from "@/lib/auth/types";

export function LoginForm({ registered }: { registered: boolean }) {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as AuthError | null;
        setError(body?.error?.message ?? "Sign in could not be completed. Please try again.");
        return;
      }
      router.replace("/dashboard");
      router.refresh();
    } catch {
      setError("The sign-in service could not be reached. Try again in a moment.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-page">
      <aside className="auth-aside" aria-label="AeroDK AI platform introduction">
        <div className="auth-brand"><Brand /></div>
        <div className="auth-copy">
          <span className="eyebrow">Orbital analytics platform</span>
          <h1>Understand the forces shaping <span>low Earth orbit.</span></h1>
          <p>A focused workspace for orbital observations, space weather context, and carefully qualified model estimates.</p>
          <div className="orbit-figure" aria-hidden="true"><div className="orbit-track" /><div className="planet" /></div>
        </div>
        <div className="auth-foot">RESEARCH WORKSPACE&nbsp;&nbsp;·&nbsp;&nbsp;SECURE ACCESS</div>
      </aside>
      <section className="auth-form-pane" aria-labelledby="login-title">
        <div className="auth-form-wrap">
          <div className="mobile-brand"><Brand compact /></div>
          {registered && <p className="form-success" role="status">Account created. Sign in to open your workspace.</p>}
          <span className="form-kicker">AERODK WORKSPACE / ACCESS</span>
          <h2 id="login-title">Welcome back</h2>
          <p className="form-subtitle">Sign in to continue to your aerospace analytics workspace.</p>
          <form className="auth-form" onSubmit={submit}>
            <div className="field">
              <label htmlFor="username">Username</label>
              <input id="username" name="username" autoComplete="username" required value={username} onChange={(event) => setUsername(event.target.value)} placeholder="Your username" />
            </div>
            <div className="field">
              <label htmlFor="password">Password</label>
              <input id="password" name="password" type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" />
            </div>
            {error && <div className="form-error" role="alert">{error}</div>}
            <button className="button-primary" type="submit" disabled={submitting}>
              {submitting ? "Signing in…" : "Sign in"}
              {!submitting && <span aria-hidden="true">→</span>}
            </button>
          </form>
          <p className="auth-switch">New to AeroDK? <Link href="/register">Create an account</Link></p>
          <p className="auth-legal">Model outputs are scientific estimates, not guaranteed orbital measurements.</p>
        </div>
      </section>
    </main>
  );
}
