import { useEffect, useState } from 'react'
import {
  type BeforeInstallPromptEvent,
  dismissInstall,
  iosInstallHint,
  isIosSafari,
  isStandaloneDisplay,
  wasInstallDismissed,
} from '../pwa/install'
import { Button } from './ui'

export function InstallBanner({ compact = false }: { compact?: boolean }) {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(null)
  const [hidden, setHidden] = useState(() => wasInstallDismissed() || isStandaloneDisplay())
  const [iosHint, setIosHint] = useState(false)
  const ios = isIosSafari()

  useEffect(() => {
    function onPrompt(event: Event) {
      event.preventDefault()
      setDeferred(event as BeforeInstallPromptEvent)
    }
    function onInstalled() {
      setHidden(true)
      setDeferred(null)
    }
    window.addEventListener('beforeinstallprompt', onPrompt)
    window.addEventListener('appinstalled', onInstalled)
    return () => {
      window.removeEventListener('beforeinstallprompt', onPrompt)
      window.removeEventListener('appinstalled', onInstalled)
    }
  }, [])

  if (hidden && !compact) return null
  if (!compact && !deferred && !ios) return null

  async function install() {
    if (ios) {
      setIosHint(true)
      return
    }
    if (!deferred) return
    await deferred.prompt()
    const choice = await deferred.userChoice
    if (choice.outcome === 'accepted') setHidden(true)
    setDeferred(null)
  }

  function close() {
    dismissInstall()
    setHidden(true)
  }

  if (compact) {
    if (hidden) return null
    return (
      <div className="space-y-2">
        <Button className="min-h-11 w-full" onClick={() => void install()}>
          Установить приложение
        </Button>
        {ios || iosHint ? <p className="text-xs text-slate-400">{iosInstallHint()}</p> : null}
        {!deferred && !ios ? (
          <p className="text-xs text-slate-400">На Android и Windows установка появится в Chrome или Edge.</p>
        ) : null}
      </div>
    )
  }

  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3 rounded-xl border border-teal-500/30 bg-teal-950/30 px-4 py-3 text-sm text-teal-50">
      <div className="min-w-0 flex-1">
        <p className="font-medium">Установить приложение</p>
        <p className="mt-1 text-teal-100/80">
          {ios || iosHint
            ? `На iPhone: ${iosInstallHint()}`
            : 'Добавьте VisionGuard AI на главный экран или рабочий стол для быстрого запуска.'}
        </p>
      </div>
      <div className="flex gap-2">
        <Button className="min-h-11" onClick={() => void install()}>
          Установить приложение
        </Button>
        <Button className="min-h-11" variant="ghost" onClick={close} aria-label="Скрыть предложение установки">
          Скрыть
        </Button>
      </div>
    </div>
  )
}

export function InstallAppButton() {
  return <InstallBanner compact />
}
