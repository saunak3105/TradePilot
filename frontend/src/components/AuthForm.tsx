"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api, ApiError } from "@/lib/api";

export default function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);

  async function handleSubmit() {
    if (submitting.current) return;
    submitting.current = true;
    setError(null);
    setInfo(null);
    setBusy(true);
    try {
      if (mode === "register") {
        await api.signup(email, password, fullName || undefined);
        setInfo("Account created. Check your email to verify, then log in.");
        setEmail("");
        setPassword("");
        setFullName("");
      } else {
        await api.login(email, password);
        router.push("/dashboard");
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else if (err instanceof TypeError && err.message.includes("fetch")) {
        setError(`Cannot reach the server at ${window.location.protocol}//${window.location.hostname}:8080. Is the backend running?`);
      } else {
        setError(`Unexpected error: ${err instanceof Error ? err.message : String(err)}`);
      }
    } finally {
      setBusy(false);
      submitting.current = false;
    }
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-sm flex-col justify-center gap-4 px-6">
      <h1 className="text-2xl font-semibold">
        {mode === "login" ? "Log in" : "Create your account"}
      </h1>

      <form onSubmit={(e) => { e.preventDefault(); handleSubmit(); }} className="flex flex-col gap-4">
        {mode === "register" && (
          <input
            className="rounded-lg border border-slate-700 bg-transparent px-3 py-2"
            placeholder="Full name (optional)"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            autoComplete="name"
          />
        )}
        <input
          className="rounded-lg border border-slate-700 bg-transparent px-3 py-2"
          placeholder="Email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          autoComplete="email"
          autoFocus
        />
        <input
          className="rounded-lg border border-slate-700 bg-transparent px-3 py-2"
          placeholder="Password (min 8 characters)"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === "login" ? "current-password" : "new-password"}
        />

        {error && <p className="text-sm text-red-400">{error}</p>}
        {info && <p className="text-sm text-teal-300">{info}</p>}

        <button
          type="submit"
          disabled={busy || !email || password.length < 8}
          className="rounded-lg bg-teal-400 px-4 py-2 font-medium text-slate-950 disabled:opacity-50"
        >
          {busy ? "Working…" : mode === "login" ? "Log in" : "Sign up"}
        </button>
      </form>

      <p className="text-sm text-slate-400">
        {mode === "login" ? (
          <>
            New here? <Link className="text-teal-300" href="/register">Create an account</Link>
          </>
        ) : (
          <>
            Already registered? <Link className="text-teal-300" href="/login">Log in</Link>
          </>
        )}
      </p>
      {/* TODO(FR-AUTH-2): Google Identity Services button -> POST /api/v1/auth/google */}
    </div>
  );
}
