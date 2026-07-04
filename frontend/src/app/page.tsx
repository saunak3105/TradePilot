import Link from "next/link";

export default function Landing() {
  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center gap-6 px-6 text-center">
      <p className="text-sm uppercase tracking-widest text-teal-300">TradePilot AI</p>
      <h1 className="text-4xl font-semibold leading-tight sm:text-5xl">
        Stock analysis, risk checks, and market news — one AI copilot.
      </h1>
      <p className="max-w-xl text-slate-400">
        US markets first. Free to start, $19 Pro, $49 Premium.
      </p>
      <div className="flex gap-3">
        <Link
          href="/register"
          className="rounded-lg bg-teal-400 px-5 py-2.5 font-medium text-slate-950 hover:bg-teal-300"
        >
          Create account
        </Link>
        <Link
          href="/login"
          className="rounded-lg border border-slate-700 px-5 py-2.5 font-medium hover:border-slate-500"
        >
          Log in
        </Link>
      </div>
    </main>
  );
}
