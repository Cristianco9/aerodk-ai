"use client";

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
      <aside className="auth-aside" aria-label="Presentación de AeroDK AI">
        <div className="auth-brand"><Brand /></div>
        <div className="auth-copy">
          <span className="eyebrow">INTELIGENCIA ORBITAL</span>
          <h1>Explora una <span>predicción orbital.</span></h1>
          <p>Inicia sesión para consultar el entrenamiento y calcular predicciones orbitales.</p>
          <div className="orbit-figure" aria-hidden="true"><div className="orbit-track" /><div className="planet" /></div>
        </div>
        <div className="auth-foot">AERODK AI&nbsp;&nbsp;·&nbsp;&nbsp;ANÁLISIS ORBITAL</div>
      </aside>
      <section className="auth-form-pane" aria-labelledby="login-title">
        <div className="auth-form-wrap">
          <div className="mobile-brand"><Brand compact /></div>
          {registered && <p className="form-success" role="status">Cuenta creada. Inicia sesión para continuar.</p>}
          <span className="form-kicker">ACCESO A AERODK</span>
          <h2 id="login-title">Iniciar sesión</h2>
          <p className="form-subtitle">Accede a tu espacio de análisis orbital.</p>
          <form className="auth-form" onSubmit={submit}>
            <div className="field">
              <label htmlFor="username">Usuario</label>
              <input id="username" name="username" autoComplete="username" required value={username} onChange={(event) => setUsername(event.target.value)} placeholder="Escribe tu usuario" />
            </div>
            <div className="field">
              <label htmlFor="password">Contraseña</label>
              <input id="password" name="password" type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Escribe tu contraseña" />
            </div>
            {error && <div className="form-error" role="alert">{error}</div>}
            <button className="button-primary" type="submit" disabled={submitting}>
              {submitting ? "Ingresando…" : "Entrar"}
              {!submitting && <span aria-hidden="true">→</span>}
            </button>
          </form>
          <p className="auth-legal">Los valores mostrados usan datos sintéticos y no son mediciones orbitales reales.</p>
        </div>
      </section>
    </main>
  );
}
