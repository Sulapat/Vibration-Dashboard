export function nice(x) {
  const e = Math.pow(10, Math.floor(Math.log10(x))), m = x / e
  return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * e
}
export function ticks(a, b, n) {
  const st = nice((b - a) / n), o = []
  for (let v = Math.ceil(a / st - 1e-9) * st; v <= b + st * 1e-6; v += st) o.push(+v.toFixed(10))
  return { o, st, dec: Math.max(0, -Math.floor(Math.log10(st) + 1e-9)) }
}
