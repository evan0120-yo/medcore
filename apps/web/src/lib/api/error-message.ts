import type { TFunction } from "i18next";

import { ApiError } from "@/lib/api/http-client";

/** 將 ApiError 之 messageKey 轉譯為目前語系友善提示（零寫死文案，對齊 CodingStyle規範 §5.2）。 */
export function resolveApiErrorMessage(error: unknown, tCommon: TFunction<"common">): string {
  if (error instanceof ApiError) {
    return tCommon(error.messageKey, { defaultValue: tCommon("errors.common.unknown") });
  }
  return tCommon("errors.common.unknown");
}
