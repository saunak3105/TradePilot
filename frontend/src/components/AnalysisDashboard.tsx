"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, AnalysisResult } from "@/lib/api";
import UsageBar from "./UsageBar";

interface Props {
  ticker: string;
}

const TABS = [
  { key: "fundamental", label: "Fundamental" },
  { key: "technical", label: "Technical" },
  { key: "sentiment", label: "Sentiment" },
  { key: "news_summary", label: "News" },
  { key: "risk_assessment", label: "Risk" },
];

export default function AnalysisDashboard({ ticker }: Props) {
  const [activeTab, setActiveTab] = useState("fundamental");

  const {
    data: response,
    isLoading,
    error,
  } = useQuery({
    queryKey: ["analyze", ticker],
    queryFn: () => api.analyze(ticker),
    enabled: !!ticker,
    staleTime: 300000,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <div className="text-center">
          <div className="mb-3 inline-block h-8 w-8 animate-spin rounded-full border-2 border-teal-500 border-t-transparent" />
          <p className="text-slate-400">Analyzing {ticker}...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-800 bg-red-900/20 p-4 text-red-300">
        <p className="font-medium">Analysis failed</p>
        <p className="mt-1 text-sm text-red-400">
          {error instanceof Error ? error.message : "An error occurred"}
        </p>
      </div>
    );
  }

  if (!response || response.results.length === 0) {
    return (
      <div className="py-8 text-center text-slate-500">
        No analysis available for {ticker}.
      </div>
    );
  }

  const activeResult = response.results.find((r) => r.analysis_type === activeTab);
  const payload = activeResult?.payload ?? {};

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-xl font-bold text-white">{ticker}</h2>
        <UsageBar />
      </div>

      <div className="mb-4 flex gap-1 overflow-x-auto rounded-lg bg-slate-800 p-1">
        {TABS.map((tab) => {
          const hasResult = response.results.some((r) => r.analysis_type === tab.key);
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              disabled={!hasResult}
              className={`rounded-md px-4 py-2 text-sm font-medium whitespace-nowrap transition-colors ${
                activeTab === tab.key
                  ? "bg-teal-600 text-white"
                  : hasResult
                    ? "text-slate-400 hover:text-white"
                    : "cursor-not-allowed text-slate-600"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        {activeResult?.cached && (
          <div className="mb-3 text-xs text-slate-600">Cached result</div>
        )}
        <AnalysisContent type={activeTab} payload={payload} />
      </div>
    </div>
  );
}

function AnalysisContent({ type, payload }: { type: string; payload: Record<string, unknown> }) {
  if (payload.error) {
    return (
      <p className="text-slate-400">
        {String(payload.summary || "Analysis temporarily unavailable.")}
      </p>
    );
  }

  switch (type) {
    case "fundamental":
      return <FundamentalView data={payload} />;
    case "technical":
      return <TechnicalView data={payload} />;
    case "sentiment":
      return <SentimentView data={payload} />;
    case "news_summary":
      return <NewsSummaryView data={payload} />;
    case "risk_assessment":
      return <RiskView data={payload} />;
    default:
      return <pre className="text-sm text-slate-300">{JSON.stringify(payload, null, 2)}</pre>;
  }
}

function FundamentalView({ data }: { data: Record<string, unknown> }) {
  const metrics = (data.key_metrics ?? {}) as Record<string, string>;
  return (
    <div className="space-y-4">
      <p className="text-slate-300">{String(data.summary)}</p>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {Object.entries(metrics).map(([k, v]) => (
          <div key={k} className="rounded-lg bg-slate-800 p-3">
            <div className="text-xs text-slate-500">{k.replace(/_/g, " ")}</div>
            <div className="mt-1 text-sm text-slate-200">{String(v)}</div>
          </div>
        ))}
      </div>
      <div className="flex gap-4 text-sm">
        <span className="text-slate-500">Valuation:</span>
        <span className="text-slate-300">{String(data.valuation)}</span>
      </div>
      <div className="flex gap-4 text-sm">
        <span className="text-slate-500">Recommendation:</span>
        <span className="font-medium text-teal-300">{String(data.recommendation)}</span>
      </div>
    </div>
  );
}

function TechnicalView({ data }: { data: Record<string, unknown> }) {
  const indicators = (data.indicators ?? {}) as Record<string, string>;
  return (
    <div className="space-y-4">
      <p className="text-slate-300">{String(data.summary)}</p>
      <div className="flex gap-4">
        <span className={`rounded-full px-3 py-1 text-xs font-medium ${
          data.trend === "bullish" ? "bg-green-900 text-green-300" :
          data.trend === "bearish" ? "bg-red-900 text-red-300" :
          "bg-slate-800 text-slate-300"
        }`}>
          {String(data.trend)}
        </span>
        {String(data.pattern) && String(data.pattern) !== "none" && (
          <span className="rounded-full bg-slate-800 px-3 py-1 text-xs text-slate-300">
            Pattern: {String(data.pattern)}
          </span>
        )}
      </div>
      <div className="grid grid-cols-2 gap-4">
        {Object.entries(indicators).map(([k, v]) => (
          <div key={k} className="rounded-lg bg-slate-800 p-3">
            <div className="text-xs text-slate-500">{k.replace(/_/g, " ")}</div>
            <div className="mt-1 text-sm text-slate-200">{String(v)}</div>
          </div>
        ))}
      </div>
      <div className="flex gap-4 text-sm">
        <span className="text-slate-500">Recommendation:</span>
        <span className="font-medium text-teal-300">{String(data.recommendation)}</span>
      </div>
    </div>
  );
}

function SentimentView({ data }: { data: Record<string, unknown> }) {
  const score = typeof data.sentiment_score === "number" ? data.sentiment_score : 0.5;
  const themes = (data.key_themes ?? []) as string[];
  const risks = (data.risks ?? []) as string[];
  return (
    <div className="space-y-4">
      <p className="text-slate-300">{String(data.summary)}</p>
      <div className="flex items-center gap-4">
        <div className="text-3xl font-bold text-white">{(score * 100).toFixed(0)}%</div>
        <div>
          <div className="text-sm text-slate-500">Sentiment Score</div>
          <div className="text-sm text-slate-300">{String(data.overall_sentiment)}</div>
        </div>
      </div>
      <div className="h-3 w-full overflow-hidden rounded-full bg-slate-800">
        <div
          className={`h-full rounded-full ${
            score > 0.6 ? "bg-green-500" : score > 0.4 ? "bg-yellow-500" : "bg-red-500"
          }`}
          style={{ width: `${score * 100}%` }}
        />
      </div>
      {themes.length > 0 && (
        <div>
          <div className="mb-2 text-xs text-slate-500">Key Themes</div>
          <div className="flex flex-wrap gap-2">
            {themes.map((t, i) => (
              <span key={i} className="rounded-full bg-slate-800 px-3 py-1 text-xs text-slate-300">
                {t}
              </span>
            ))}
          </div>
        </div>
      )}
      {risks.length > 0 && (
        <div>
          <div className="mb-2 text-xs text-slate-500">Risks</div>
          <ul className="list-inside list-disc space-y-1 text-sm text-slate-400">
            {risks.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function NewsSummaryView({ data }: { data: Record<string, unknown> }) {
  const headlines = (data.headlines ?? []) as Array<{
    title: string;
    sentiment: string;
    impact: string;
  }>;
  return (
    <div className="space-y-4">
      <p className="text-slate-300">{String(data.summary)}</p>
      {headlines.length > 0 && (
        <div className="space-y-2">
          {headlines.map((h, i) => (
            <div key={i} className="flex items-start gap-3 rounded-lg bg-slate-800 p-3">
              <span
                className={`mt-0.5 h-2 w-2 flex-shrink-0 rounded-full ${
                  h.sentiment === "positive"
                    ? "bg-green-500"
                    : h.sentiment === "negative"
                      ? "bg-red-500"
                      : "bg-slate-500"
                }`}
              />
              <div>
                <div className="text-sm text-slate-200">{h.title}</div>
                <div className="mt-1 text-xs text-slate-500">
                  Impact: {h.impact} · Sentiment: {h.sentiment}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
      {String(data.outlook) && (
        <div className="rounded-lg bg-slate-800 p-3 text-sm text-slate-400">
          <span className="text-slate-500">Outlook:</span> {String(data.outlook)}
        </div>
      )}
    </div>
  );
}

function RiskView({ data }: { data: Record<string, unknown> }) {
  const risks = (data.key_risks ?? []) as Array<{
    risk: string;
    severity: string;
    likelihood: string;
  }>;
  const score = typeof data.risk_score === "number" ? data.risk_score : 0.5;
  return (
    <div className="space-y-4">
      <p className="text-slate-300">{String(data.summary)}</p>
      <div className="flex items-center gap-4">
        <div className="text-3xl font-bold text-white">{(score * 100).toFixed(0)}%</div>
        <div>
          <div className="text-sm text-slate-500">Risk Score</div>
          <div className="text-sm text-slate-300">{String(data.overall_risk)} risk</div>
        </div>
      </div>
      <div className="h-3 w-full overflow-hidden rounded-full bg-slate-800">
        <div
          className={`h-full rounded-full ${
            score > 0.7 ? "bg-red-500" : score > 0.4 ? "bg-yellow-500" : "bg-green-500"
          }`}
          style={{ width: `${score * 100}%` }}
        />
      </div>
      {risks.length > 0 && (
        <div className="space-y-2">
          {risks.map((r, i) => (
            <div key={i} className="flex items-start gap-3 rounded-lg bg-slate-800 p-3">
              <span
                className={`mt-0.5 h-2 w-2 flex-shrink-0 rounded-full ${
                  r.severity === "high" ? "bg-red-500" :
                  r.severity === "medium" ? "bg-yellow-500" : "bg-green-500"
                }`}
              />
              <div className="text-sm text-slate-300">
                {r.risk}
                <div className="mt-1 text-xs text-slate-500">
                  Severity: {r.severity} · Likelihood: {r.likelihood}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
