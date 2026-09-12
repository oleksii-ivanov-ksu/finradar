import { baseCompile } from '@intlify/message-compiler'
import { describe, expect, it } from 'vitest'

import en from './en.json'
import uk from './uk.json'

/* Every message must compile with the vue-i18n message compiler: a bare "@" (e-mail
   addresses), "|" or unbalanced braces are only warnings in development but throw in the
   production build and leave the page empty. */
function collect(node: unknown, path: string, out: [string, string][]) {
  if (typeof node === 'string') out.push([path, node])
  else if (Array.isArray(node)) node.forEach((v, i) => collect(v, `${path}[${i}]`, out))
  else if (node && typeof node === 'object')
    for (const [k, v] of Object.entries(node)) collect(v, path ? `${path}.${k}` : k, out)
}

describe.each([
  ['en', en],
  ['uk', uk],
])('%s messages', (_locale, messages) => {
  it('all compile', () => {
    const entries: [string, string][] = []
    collect(messages, '', entries)
    const broken = entries.filter(([, msg]) => {
      const errors: string[] = []
      try {
        baseCompile(msg, { onError: (e) => errors.push(e.message) })
      } catch (e) {
        errors.push(String(e))
      }
      return errors.length > 0
    })
    expect(broken.map(([path]) => path)).toEqual([])
  })
})
