import { useQuery } from "@tanstack/react-query";

import { fetchHealthStatus } from "@/features/system/api/health-api";

export const HEALTH_STATUS_QUERY_KEY = ["system", "health"] as const;

export function useHealthStatus() {
  return useQuery({
    queryKey: HEALTH_STATUS_QUERY_KEY,
    queryFn: fetchHealthStatus,
    retry: false,
  });
}
