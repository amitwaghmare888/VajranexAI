import { CircleAlert } from 'lucide-react'

/** Form-level error (wrong credentials, rate limited), shown above the submit button. */
export function FormAlert({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-2 rounded-xl border border-red-500/40 bg-red-500/12 px-3.5 py-2.5 text-sm text-white"
    >
      <CircleAlert className="mt-0.5 size-4 shrink-0 text-red-400" aria-hidden />
      <span>{message}</span>
    </div>
  )
}
