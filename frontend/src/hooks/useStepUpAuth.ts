import { useCallback, useEffect, useRef, useState } from 'react'
import { verifyPassword } from '../api/auth'

const STORAGE_KEY = 'hr_tool_stepup_until'
const UNLOCK_DURATION_MS = 15 * 60 * 1000 // 15 minutes

function readUnlockedUntil(): number {
  const stored = sessionStorage.getItem(STORAGE_KEY)
  return stored ? Number(stored) : 0
}

export function useStepUpAuth() {
  const [isUnlocked, setIsUnlocked] = useState(() => Date.now() < readUnlockedUntil())
  const timerRef = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)

  // On mount, resume the countdown for a still-valid unlock left over from a
  // previous page load — this is the one legitimate use of an effect here:
  // synchronizing with sessionStorage + wall-clock time, not deriving state.
  useEffect(() => {
    const msRemaining = readUnlockedUntil() - Date.now()
    if (msRemaining > 0) {
      timerRef.current = setTimeout(() => setIsUnlocked(false), msRemaining)
    }
    return () => clearTimeout(timerRef.current)
  }, [])

  const verify = useCallback(async (password: string) => {
    await verifyPassword(password)
    const until = Date.now() + UNLOCK_DURATION_MS
    sessionStorage.setItem(STORAGE_KEY, String(until))
    clearTimeout(timerRef.current)
    setIsUnlocked(true)
    timerRef.current = setTimeout(() => setIsUnlocked(false), UNLOCK_DURATION_MS)
  }, [])

  return { isUnlocked, verify }
}
