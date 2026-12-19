export const INSTALL_DISMISS_KEY = 'vg.install.dismissed'

export interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

export function isStandaloneDisplay(win: Pick<Window, 'matchMedia'> & { navigator?: Navigator } = window): boolean {
  const standaloneMq = typeof win.matchMedia === 'function' && win.matchMedia('(display-mode: standalone)').matches
  const iosStandalone = Boolean((win.navigator as Navigator & { standalone?: boolean } | undefined)?.standalone)
  return standaloneMq || iosStandalone
}

export function isIosDevice(userAgent = typeof navigator === 'undefined' ? '' : navigator.userAgent): boolean {
  return /iphone|ipad|ipod/i.test(userAgent)
}

export function isIosSafari(
  userAgent = typeof navigator === 'undefined' ? '' : navigator.userAgent,
  vendor = typeof navigator === 'undefined' ? '' : navigator.vendor,
): boolean {
  if (!isIosDevice(userAgent)) return false
  const isWebkit = /webkit/i.test(userAgent)
  const isCriOS = /crios/i.test(userAgent)
  const isFxiOS = /fxios/i.test(userAgent)
  const isEdgiOS = /edgios/i.test(userAgent)
  return isWebkit && !isCriOS && !isFxiOS && !isEdgiOS && /safari/i.test(userAgent + vendor)
}

export function wasInstallDismissed(storage: Pick<Storage, 'getItem'> | null = typeof localStorage === 'undefined' ? null : localStorage): boolean {
  return storage?.getItem(INSTALL_DISMISS_KEY) === '1'
}

export function dismissInstall(storage: Pick<Storage, 'setItem'> | null = typeof localStorage === 'undefined' ? null : localStorage): void {
  storage?.setItem(INSTALL_DISMISS_KEY, '1')
}

export function iosInstallHint(): string {
  return 'Поделиться → На экран «Домой»'
}
