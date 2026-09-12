/** Minimal, safe rendering of the assistant's light markdown (bold, bullets, paragraphs).
 *  Everything is HTML-escaped first; only `**bold**` and `- item` lists are interpreted. */
function escapeHtml(text: string): string {
  return text
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
}

export function renderMarkdownLite(text: string): string {
  const lines = escapeHtml(text.trim()).split('\n')
  const out: string[] = []
  let inList = false
  for (const raw of lines) {
    const line = raw.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
    const item = line.match(/^\s*[-•*]\s+(.*)$/)
    if (item) {
      if (!inList) {
        out.push('<ul>')
        inList = true
      }
      out.push(`<li>${item[1]}</li>`)
      continue
    }
    if (inList) {
      out.push('</ul>')
      inList = false
    }
    if (line.trim()) out.push(`<p>${line}</p>`)
  }
  if (inList) out.push('</ul>')
  return out.join('')
}
