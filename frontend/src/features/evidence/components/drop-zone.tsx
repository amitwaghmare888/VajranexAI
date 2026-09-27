import { CloudUpload } from 'lucide-react'
import { useId, useState, type DragEvent } from 'react'

import { cn } from '@/shared/lib/utils'

/** File types offered by the browse dialog (the server checks content, not extensions). */
const ACCEPT = '.txt,.pdf,.png,.jpg,.jpeg,.webp,.wav,.mp3,.ogg,.opus,.m4a'

/** Dashed drop area with a keyboard-reachable "browse" (DESIGN.md 9.5). */
export function DropZone({
  onFiles,
  disabled = false,
}: {
  onFiles: (files: File[]) => void
  disabled?: boolean
}) {
  const inputId = useId()
  const [over, setOver] = useState(false)

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setOver(false)
    if (!disabled) onFiles(Array.from(event.dataTransfer.files))
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault()
        setOver(true)
      }}
      onDragLeave={() => {
        setOver(false)
      }}
      onDrop={onDrop}
      className={cn(
        'flex flex-col items-center gap-2 rounded-lg border border-dashed px-6 py-8 text-center transition-colors duration-150',
        over ? 'border-primary bg-primary/5' : 'bg-surface-2/40',
        disabled && 'opacity-60',
      )}
    >
      <span className="flex size-9 items-center justify-center rounded-full bg-surface-3">
        <CloudUpload className="size-4 text-primary" aria-hidden />
      </span>
      <p className="text-sm font-medium">
        Drop evidence here or{' '}
        <label
          htmlFor={inputId}
          className="cursor-pointer text-primary underline-offset-2 focus-within:underline hover:underline"
        >
          browse
          <input
            id={inputId}
            type="file"
            multiple
            accept={ACCEPT}
            disabled={disabled}
            aria-label="Choose evidence files"
            className="sr-only"
            onChange={(event) => {
              onFiles(Array.from(event.target.files ?? []))
              event.target.value = ''
            }}
          />
        </label>
      </p>
      <p className="text-xs text-muted-foreground">
        WhatsApp export (.txt), screenshots, PDF, voice notes · up to 20 MB each
      </p>
    </div>
  )
}
