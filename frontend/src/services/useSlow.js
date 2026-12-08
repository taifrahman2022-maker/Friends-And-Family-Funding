import { useEffect, useState } from 'react'

// True once `active` has stayed true for `after` milliseconds. Used to explain a long wait
// (usually the server waking up) instead of leaving people staring at a spinner.
export default function useSlow(active, after = 3000) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    if (!active) {
      setSlow(false)
      return undefined
    }
    const id = setTimeout(() => setSlow(true), after)
    return () => clearTimeout(id)
  }, [active, after])
  return slow
}
