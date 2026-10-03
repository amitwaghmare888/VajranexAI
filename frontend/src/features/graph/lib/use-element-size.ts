import { useEffect, useState } from 'react'

/**
 * The element's content size, updated as it resizes (0 x 0 until an element is given). A
 * transient 0 width or height (while the element is detached or hidden) is ignored, so a
 * canvas already shown is never unmounted for it.
 */
export function useElementSize(element: HTMLElement | null): { width: number; height: number } {
  const [size, setSize] = useState({ width: 0, height: 0 })
  useEffect(() => {
    if (!element) return
    const measure = () => {
      const width = element.clientWidth
      const height = element.clientHeight
      if (width === 0 || height === 0) return
      setSize((current) =>
        current.width === width && current.height === height ? current : { width, height },
      )
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => {
      observer.disconnect()
    }
  }, [element])
  return size
}
