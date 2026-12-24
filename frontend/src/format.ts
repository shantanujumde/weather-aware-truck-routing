export function duration(seconds: number): string {
  const total = Math.round(seconds / 60);
  const hours = Math.floor(total / 60);
  const minutes = total % 60;
  if (!hours) return `${minutes} min`;
  return minutes ? `${hours} h ${minutes} min` : `${hours} h`;
}

export const miles = (value: number) =>
  `${value > 0 && value < 1 ? "<1" : Math.round(value).toLocaleString("en-US")} mi`;

/** For example "Fri, Dec 25, 2:15 PM CST". */
export function localTime(iso: string | number | Date, timeZone: string): string {
  return new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
    timeZone,
  }).format(new Date(iso));
}
