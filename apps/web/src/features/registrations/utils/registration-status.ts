import type { RegistrationStatus } from "@/lib/api/generated/types.gen";

/** 依掛號 8 態回傳統一語意 Badge 變體（抽離至 utils 滿足 React Fast Refresh 規則）。 */
export function registrationStatusBadgeVariant(status: RegistrationStatus) {
  switch (status) {
    case "CHECKED_IN":
    case "COMPLETED":
      return "success" as const;
    case "BOOKED":
    case "IN_CONSULTATION":
      return "default" as const;
    case "SUSPENDED_PENDING_RESCHEDULE":
    case "SKIPPED":
      return "warning" as const;
    case "CANCELLED":
    case "NO_SHOW":
      return "destructive" as const;
  }
}
