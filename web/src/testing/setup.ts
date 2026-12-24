import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// jsdom has none of these
vi.stubGlobal(
  'ResizeObserver',
  class {
    observe() {}
    disconnect() {}
  },
)
URL.createObjectURL = () => 'blob:test'
URL.revokeObjectURL = () => {}
window.scrollTo = () => {}
HTMLMediaElement.prototype.play = async () => {}
HTMLMediaElement.prototype.pause = () => {}
HTMLDialogElement.prototype.showModal = function () {
  this.open = true
}

afterEach(() => {
  cleanup()
  localStorage.clear()
})
