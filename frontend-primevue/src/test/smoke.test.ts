import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'

// Smoke test — verifies the test runner is wired up correctly
describe('Vitest setup', () => {
  it('works', () => {
    expect(1 + 1).toBe(2)
  })
})
