/** 排班前端時間與日期純函式（一律對齊後端 Asia/Taipei 診所時區與半開區間 [start, end) 規範）。 */

export function parseHhmmToMinutes(value: string): number | null {
  const match = /^(\d{2}):(\d{2})(?::\d{2})?$/.exec(value.trim());
  if (!match) {
    return null;
  }
  const hours = Number(match[1]);
  const minutes = Number(match[2]);
  if (hours < 0 || hours > 23 || minutes < 0 || minutes > 59) {
    return null;
  }
  return hours * 60 + minutes;
}

export function isValidTimeRange(start: string, end: string): boolean {
  const s = parseHhmmToMinutes(start);
  const e = parseHhmmToMinutes(end);
  if (s === null || e === null) {
    return false;
  }
  return e > s;
}

/** 半開區間 [start, end) 嚴格交錯判定（12:00 接 12:00 回 false，絕不誤判交錯，對齊 02_02/D-03）。 */
export function timeRangesOverlap(
  startA: string,
  endA: string,
  startB: string,
  endB: string,
): boolean {
  const sA = parseHhmmToMinutes(startA);
  const eA = parseHhmmToMinutes(endA);
  const sB = parseHhmmToMinutes(startB);
  const eB = parseHhmmToMinutes(endB);
  if (sA === null || eA === null || sB === null || eB === null) {
    return false;
  }
  return sA < eB && sB < eA;
}

function formatUtcDateIso(utcDate: Date): string {
  const y = utcDate.getUTCFullYear();
  const m = String(utcDate.getUTCMonth() + 1).padStart(2, "0");
  const d = String(utcDate.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function parseIsoDateUtc(isoDate: string): Date {
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(y ?? 2027, (m ?? 1) - 1, d ?? 1));
}

export function addDaysIso(isoDate: string, offsetDays: number): string {
  const base = parseIsoDateUtc(isoDate);
  base.setUTCDate(base.getUTCDate() + offsetDays);
  return formatUtcDateIso(base);
}

/** 取得診所當地時區（Asia/Taipei）之今日（或加減天數）YYYY-MM-DD。 */
export function getTaipeiDateIso(offsetDays = 0): string {
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Taipei",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  const taipeiToday = formatter.format(new Date());
  return offsetDays === 0 ? taipeiToday : addDaysIso(taipeiToday, offsetDays);
}

/** 計算下週一至下週日之預設套用日期區間（對齊 02_02/D-06）。 */
export function getNextWeekIsoRange(): { startDate: string; endDate: string } {
  const todayIso = getTaipeiDateIso(0);
  const utc = parseIsoDateUtc(todayIso);
  // getUTCDay(): 0=Sun, 1=Mon, ..., 6=Sat -> ISO weekday 1..7
  const isoDay = utc.getUTCDay() === 0 ? 7 : utc.getUTCDay();
  const daysToNextMonday = 8 - isoDay;
  const startDate = addDaysIso(todayIso, daysToNextMonday);
  const endDate = addDaysIso(startDate, 6);
  return { startDate, endDate };
}
