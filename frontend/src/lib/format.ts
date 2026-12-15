export const pct = (x: number | null | undefined, digits = 2) => (typeof x === "number" ? (x * 100).toFixed(digits) + "%" : "–");
export const f4 = (x: number | null | undefined) => (typeof x === "number" ? x.toFixed(4) : "–");
export const int = (x: number | null | undefined) => (typeof x === "number" ? x.toLocaleString("en-US") : "–");
export const titleCase = (s: string) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
