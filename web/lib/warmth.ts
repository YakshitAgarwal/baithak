// Cold -> warm ramp: the one colour system in the app. 0 = by the door, 10 = by the heater.
const STOPS: [number, [number, number, number]][] = [
  [0, [112, 156, 205]],
  [3.5, [190, 207, 222]],
  [5, [236, 226, 196]],
  [7, [243, 176, 84]],
  [10, [214, 64, 28]],
];

export function warmthColor(w: number): string {
  const v = Math.max(0, Math.min(10, w));
  for (let i = 1; i < STOPS.length; i++) {
    const [b, cb] = STOPS[i];
    const [a, ca] = STOPS[i - 1];
    if (v <= b) {
      const t = (v - a) / (b - a);
      return `rgb(${ca.map((c, k) => Math.round(c + (cb[k] - c) * t)).join(",")})`;
    }
  }
  return "rgb(214,64,28)";
}

export const tableNumber = (id: string) => String(parseInt(id.replace(/\D/g, ""), 10) || id);
