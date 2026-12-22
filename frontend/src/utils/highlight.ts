/** Split a passage around a quote. Offsets come from the server and count code points, as
 *  Python does; `Array.from` counts the same way (a plain slice would count UTF-16 units). */
export function splitAt(text: string, start: number, end: number): [string, string, string] {
  const chars = Array.from(text)
  return [
    chars.slice(0, start).join(''),
    chars.slice(start, end).join(''),
    chars.slice(end).join(''),
  ]
}
