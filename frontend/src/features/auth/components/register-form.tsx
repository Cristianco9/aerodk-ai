"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ChangeEvent, type FormEvent } from "react";

import { Brand } from "@/features/auth/components/brand";
import type { AuthError } from "@/lib/auth/types";

export function RegisterForm() {
  const router = useRouter();
  const [values, setValues] = useState({ username: "", email: "", first_name: "", last_name: "", password: "", password_confirm: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function update(event: ChangeEvent<HTMLInputElement>) {
    setValues((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (values.password.length < 8) {
      setError("Use a password with at least 8 characters.");
      return;
    }
    if (values.password !== values.password_confirm) {
      setError("The passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const response = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(values),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as AuthError | null;
        setError(body?.error?.message ?? "Account could not be created. Review your details and try again.");
        return;
      }
      router.replace("/login?registered=1");
    } catch {
      setError("The registration service could not be reached. Try again in a moment.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-page">
      <aside className="auth-aside" aria-label="AeroDK AI platform introduction">
        <div className="auth-brand"><Brand /></div>
        <div className="auth-copy">
          <span className="eyebrow">Research starts with good data</span>
          <h1>Build a clearer picture of <span>orbital change.</span></h1>
          <p>Create a private workspace for satellite data, space weather context, and reproducible analysis.</p>
          <div className="orbit-figure" aria-hidden="true"><div className="orbit-track" /><div className="planet" /></div>
        </div>
        <div className="auth-foot">PERSONAL WORKSPACE&nbsp;&nbsp;·&nbsp;&nbsp;PRIVATE BY DEFAULT</div>
      </aside>
      <section className="auth-form-pane" aria-labelledby="register-title">
        <div className="auth-form-wrap">
          <div className="mobile-brand"><Brand compact /></div>
          <span className="form-kicker">AERODK WORKSPACE / REGISTRATION</span>
          <h2 id="register-title">Create your account</h2>
          <p className="form-subtitle">Your datasets and prediction history stay scoped to your account.</p>
          <form className="auth-form" onSubmit={submit}>
            <div className="field"><label htmlFor="username">Username</label><input id="username" name="username" autoComplete="username" minLength={3} maxLength={150} required value={values.username} onChange={update} placeholder="Choose a username" /></div>
            <div className="field"><label htmlFor="email">Email</label><input id="email" name="email" type="email" autoComplete="email" required value={values.email} onChange={update} placeholder="you@example.org" /></div>
            <div className="field"><label htmlFor="first_name">First name <span>(optional)</span></label><input id="first_name" name="first_name" autoComplete="given-name" maxLength={150} value={values.first_name} onChange={update} placeholder="First name" /></div>
            <div className="field"><label htmlFor="last_name">Last name <span>(optional)</span></label><input id="last_name" name="last_name" autoComplete="family-name" maxLength={150} value={values.last_name} onChange={update} placeholder="Last name" /></div>
            <div className="field"><label htmlFor="password">Password</label><input id="password" name="password" type="password" autoComplete="new-password" minLength={8} required value={values.password} onChange={update} placeholder="At least 8 characters" /></div>
            <div className="field"><label htmlFor="password_confirm">Confirm password</label><input id="password_confirm" name="password_confirm" type="password" autoComplete="new-password" minLength={8} required value={values.password_confirm} onChange={update} placeholder="Enter it again" /></div>
            {error && <div className="form-error" role="alert">{error}</div>}
            <button className="button-primary" type="submit" disabled={submitting}>{submitting ? "Creating account…" : "Create account"}</button>
          </form>
          <p className="auth-switch">Already registered? <Link href="/login">Sign in</Link></p>
          <p className="auth-legal">Account creation is rate limited. Use a unique password and keep your sign-in details private.</p>
        </div>
      </section>
    </main>
  );
}
