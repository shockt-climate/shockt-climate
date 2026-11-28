import { useState, useCallback } from "react";
import { parseQuery } from "../api/client";
import type { ParseQueryResponse } from "../api/schemas";

export function useParseQuery() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const parse = useCallback(
    async (text: string): Promise<ParseQueryResponse | null> => {
      if (!text.trim()) return null;
      setLoading(true);
      setError(null);
      try {
        return await parseQuery(text);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Parse failed");
        return null;
      } finally {
        setLoading(false);
      }
    },
    []
  );

  return { parse, loading, error };
}
