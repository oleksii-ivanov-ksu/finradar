/** Resolve palette variables of `prototype.css` for libraries that need literal colours. */
export function cssColors(names: string[]): string[] {
  const style = getComputedStyle(document.documentElement)
  return names.map((name) => style.getPropertyValue(name).trim() || 'currentColor')
}
