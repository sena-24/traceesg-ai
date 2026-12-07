import { describe, expect, it } from 'vitest'
import { fmt, pct } from './api'

describe('formatters', () => {
  it('formats numbers and handles null', () => { expect(fmt(12345.678)).toBe((12345.678).toLocaleString(undefined, { maximumFractionDigits: 2 })); expect(fmt(null)).toBe('—') })
  it('formats percentages', () => { expect(pct(0.756)).toBe('76%'); expect(pct(undefined)).toBe('—') })
})
