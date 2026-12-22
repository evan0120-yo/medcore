import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

/** 合併 Tailwind CSS 類別名稱（shadcn/ui 共用工具）。 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
