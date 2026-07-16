"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api, hasSession } from "@/lib/api";
import StockSearch from "@/components/StockSearch";
import AnalysisDashboard from "@/components/AnalysisDashboard";

const NAV = [
  { label: "Overview", id: "overview" },
  { label: "Stock Analysis", id: "analysis" },
  { label: "Risk", id: "risk" },
  { label: "News", id: "news" },
];

export default function Dashboard() {
  const router = useRouter();
  const [selectedTicker, setSelectedTicker] = useState<string | null>(null);
  const [activeNav, setActiveNav] = useState("analysis");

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
    return <main className="p-8 text-slate-400">Loading your dashboard...</main>;
  }

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-56 flex-col gap-1 border-r border-slate-800 p-4 sm:flex">
        <p className="mb-4 font-semibold text-teal-300">TradePilot</p>
        {NAV.map((item) => (
          <button
            key={item.id}
            onClick={() => setActiveNav(item.id)}
            className={`rounded-md px-3 py-2 text-left text-sm ${
              activeNav === item.id ? "bg-slate-800 text-white" : "text-slate-400 hover:text-white"
            }`}
          >
            {item.label}
          </button>
        ))}
        <button
          onClick={() => api.logout().then(() => router.replace("/login"))}
          className="mt-auto rounded-md border border-slate-700 px-3 py-2 text-left text-sm hover:border-slate-500"
        >
          Log out
        </button>
      </aside>

      <main className="flex-1 p-8">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold">
              Welcome{user.full_name ? `, ${user.full_name}` : ""}
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              {user.email} · {user.tier.toUpperCase()} tier
              {!user.is_verified && " · email not verified"}
            </p>
          </div>
        </div>

        <div className="mb-6">
          <StockSearch onSelect={setSelectedTicker} />
        </div>

        {selectedTicker ? (
          <AnalysisDashboard ticker={selectedTicker} />
        ) : (
          <div className="rounded-xl border border-slate-800 p-8 text-center">
            <h2 className="text-lg font-medium text-slate-300">Stock Analysis Agent</h2>
            <p className="mt-2 text-sm text-slate-500">
              Search for a stock ticker above to get AI-powered analysis.
            </p>
            <p className="mt-1 text-xs text-slate-600">
              Analysis includes fundamental, technical, sentiment, news, and risk assessment.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
