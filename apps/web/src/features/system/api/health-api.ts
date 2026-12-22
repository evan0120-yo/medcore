import type { HealthResponseDto } from "@/lib/api/generated";
import { httpClient } from "@/lib/api/http-client";

/** 查詢系統健康狀態：允許 503 degraded 回傳相同結構 JSON 供頁面明確顯示異常相依（對齊 D-05、D-17）。 */
export async function fetchHealthStatus(): Promise<HealthResponseDto> {
  return httpClient<HealthResponseDto>("/api/v1/health", {
    method: "GET",
    acceptedStatuses: [503],
  });
}
