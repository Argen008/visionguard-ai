import { describe, expect, it } from 'vitest'
import {
  INSTALL_DISMISS_KEY,
  dismissInstall,
  iosInstallHint,
  isIosSafari,
  isStandaloneDisplay,
  wasInstallDismissed,
} from './install'

describe('PWA install helpers', () => {
  it('detects iOS Safari and ignores Chrome on iOS', () => {
    expect(
      isIosSafari(
        'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
        'Apple Computer, Inc.',
      ),
    ).toBe(true)
    expect(
      isIosSafari(
        'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/120.0.0.0 Mobile/15E148 Safari/604.1',
        'Apple Computer, Inc.',
      ),
    ).toBe(false)
    expect(isIosSafari('Mozilla/5.0 (Linux; Android 14) Chrome/120.0.0.0 Mobile Safari/537.36', 'Google Inc.')).toBe(false)
  })

  it('returns the Russian iOS home-screen hint', () => {
    expect(iosInstallHint()).toBe('Поделиться → На экран «Домой»')
  })

  it('persists banner dismissal', () => {
    const store = new Map<string, string>()
    const storage = {
      getItem: (key: string) => store.get(key) ?? null,
      setItem: (key: string, value: string) => {
        store.set(key, value)
      },
    }
    expect(wasInstallDismissed(storage)).toBe(false)
    dismissInstall(storage)
    expect(store.get(INSTALL_DISMISS_KEY)).toBe('1')
    expect(wasInstallDismissed(storage)).toBe(true)
  })

  it('treats standalone display mode as already installed', () => {
    const win = {
      matchMedia: (query: string) => ({ matches: query.includes('standalone') }) as MediaQueryList,
      navigator: { standalone: false } as unknown as Navigator,
    }
    expect(isStandaloneDisplay(win)).toBe(true)
  })
})
