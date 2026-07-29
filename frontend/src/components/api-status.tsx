"use client";

import { useEffect, useState } from "react";

type Status = "loading" | "online" | "offline";

const labels: Record<Status, string> = {
  loading: "Loading",
  online: "API Online",
  offline: "API Offline",
};

export function ApiStatus() {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL;
  const [status, setStatus] = useState<Status>(apiUrl ? "loading" : "offline");

  useEffect(() => {
    if (!apiUrl) {
      return;
    }

    const controller = new AbortController();
    fetch(`${apiUrl}/api/v1/health`, { signal: controller.signal })
      .then((response) => {
        setStatus(response.ok ? "online" : "offline");
      })
      .catch(() => setStatus("offline"));

    return () => controller.abort();
  }, [apiUrl]);

  return (
    <div className="status-pill" aria-live="polite">
      <span className={`status-dot status-${status}`} />
      <span>{labels[status]}</span>
    </div>
  );
}
