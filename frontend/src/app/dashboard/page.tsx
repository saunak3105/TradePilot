"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api, hasSession } from "@/lib/api";

const NAV = [
  { label: "Overview", ready: true },
  { label: "Stock Analysis", ready: false }, // Week 3–5
  { label: "Risk", ready: false },
  { label: "News", ready: false },
];

export default function Dashboard() {
  const router = useRouter();

  const { data: user, isLoading, isError } = useQuery({
    queryKey: ["me"],
    queryFn: api.me,
    retry: false,
    enabled: hasSession(),
  });

  useEffect(() => {
    if (!hasSession() || isError) {
      router.replace("/login");
    }
  }, [isError, router]);

  if (isLoading || !user) {
    return <main className="p-8 text-slate-400">Loading your dashboard…</main>;
  }

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-56 flex-col gap-1 border-r border-slate-800 p-4 sm:flex">
        <p className="mb-4 font-semibold text-teal-300">TradePilot</p>
        {NAV.map((item) => (
          <span
            key={item.label}
            className={`rounded-md px-3 py-2 text-sm ${
              item.ready ? "bg-slate-800" : "cursor-not-allowed text-slate-600"
            }`}
          >
            {item.label}
            {!item.ready && " · soon"}
          </span>
        ))}
        <button
          onClick={() => api.logout().then(() => router.replace("/login"))}
          className="mt-auto rounded-md border border-slate-700 px-3 py-2 text-left text-sm hover:border-slate-500"
        >
          Log out
        </button>
      </aside>

      <main className="flex-1 p-8">
        <h1 className="text-2xl font-semibold">Welcome{user.full_name ? `, ${user.full_name}` : ""}</h1>
        <p className="mt-1 text-slate-400">
          {user.email} · {user.tier.toUpperCase()} tier
          {!user.is_verified && " · email not verified"}
        </p>
        <div className="mt-8 rounded-xl border border-slate-800 p-6">
          <h2 className="font-medium">Stock Analysis Agent</h2>
          <p className="mt-1 text-sm text-slate-400">
            Coming in the next milestone (Week 3–5). Auth, billing tiers, and infra are live.
          </p>
        </div>
      </main>
    </div>
  );
}
