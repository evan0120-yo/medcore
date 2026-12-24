import type { AuditEventType, AuditLogListResponseDto } from "@/lib/api/generated/types.gen";
import { httpClient } from "@/lib/api/http-client";

export interface AuditLogsFilterParams {
  from?: string;
  to?: string;
  actorUserId?: string;
  eventType?: AuditEventType | "";
  page?: number;
  pageSize?: number;
}

export function fetchAuditLogs(params: AuditLogsFilterParams): Promise<AuditLogListResponseDto> {
  const searchParams = new URLSearchParams();
  if (params.from) {
    searchParams.set("from", params.from);
  }
  if (params.to) {
    searchParams.set("to", params.to);
  }
  if (params.actorUserId) {
    searchParams.set("actorUserId", params.actorUserId);
  }
  if (params.eventType) {
    searchParams.set("eventType", params.eventType);
  }
  searchParams.set("page", String(params.page ?? 1));
  searchParams.set("pageSize", String(params.pageSize ?? 20));

  return httpClient<AuditLogListResponseDto>(`/api/v1/audit-logs?${searchParams.toString()}`);
}
