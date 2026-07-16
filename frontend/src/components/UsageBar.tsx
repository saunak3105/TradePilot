"use client";

import { useQuery } from "@tanstack/react-query";
import { api, UsageInfo } from "@/lib/api";

export default function UsageBar() {
  const { data: usage } = useQuery<UsageInfo>({
    queryKey: ["usage"],
    queryFn: api.getUsage,
    refetchInterval: 60000,
  });

  if (!usage) return null;

  const isUnlimited = usage.limit === -1;
  const pct = isUnlimited ? 0 : Math.round((usage.used / usage.limit) * 100);
  const isLow = !isUnlimited && usage.remaining <= 2;

  return (
    <div className="flex items-center gap-3 text-sm">
      <span className="text-slate-400">Daily analyses:</span>
      {isUnlimited ? (
        <span className="text-teal-300">{usage.used} used (unlimited)</span>
      ) : (
        <>
          <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-700">
            <div
              className={`h-full rounded-full transition-all ${
                isLow ? "bg-red-500" : pct > 60 ? "bg-yellow-500" : "bg-teal-500"
              }`}
              style={{ width: `${Math.min(pct, 100)}%` }}
            />
          </div>
          <span className={isLow ? "text-red-400" : "text-slate-400"}>
            {usage.remaining} remaining
          </span>
        </>
      )}
    </div>
  );
}
