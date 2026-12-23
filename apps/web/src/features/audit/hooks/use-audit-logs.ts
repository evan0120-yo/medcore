import { useQuery } from "@tanstack/react-query";

import { type AuditLogsFilterParams, fetchAuditLogs } from "@/features/audit/api/audit-api";

export function useAuditLogs(params: AuditLogsFilterParams) {
  return useQuery({
    queryKey: ["audit", "logs", params],
    queryFn: () => fetchAuditLogs(params),
  });
}
