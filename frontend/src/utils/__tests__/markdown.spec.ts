import { describe, expect, it } from 'vitest'

import { renderMarkdownLite } from '../markdown'

describe('renderMarkdownLite', () => {
  it('renders bold and lists, escapes html', () => {
    expect(renderMarkdownLite('**NVDA** is <b>big</b>\n- one\n- two\n\nEnd')).toBe(
      '<p><b>NVDA</b> is &lt;b&gt;big&lt;/b&gt;</p><ul><li>one</li><li>two</li></ul><p>End</p>',
    )
  })
})
