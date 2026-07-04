import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 text-slate-200">
      <h1 className="text-4xl font-bold">404</h1>
      <p className="text-slate-400">Page not found</p>
      <Link
        href="/"
        className="rounded-lg bg-teal-400 px-4 py-2 font-medium text-slate-950"
      >
        Go home
      </Link>
    </div>
  );
}
