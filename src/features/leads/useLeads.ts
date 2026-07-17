import { useCallback, useEffect, useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type { Lead } from "@/lib/api/types";

export function useLeads() {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);
  const [scraping, setScraping] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastScrape, setLastScrape] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await sidecarApi.bootstrap();
      setLeads(data.leads);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const scrape = useCallback(async () => {
    setScraping(true);
    setError(null);
    try {
      const result = await sidecarApi.scrape();
      setLastScrape(
        `Accepted ${result.accepted} · rejected ${result.rejected} · duplicates ${result.duplicates}`,
      );
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setScraping(false);
    }
  }, [refresh]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { leads, loading, scraping, error, lastScrape, refresh, scrape };
}
