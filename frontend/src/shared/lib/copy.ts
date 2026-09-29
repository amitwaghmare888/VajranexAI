import { toast } from 'sonner'

/** Copy `value` to the clipboard and say whether it worked (toast). */
export function copyToClipboard(value: string): void {
  navigator.clipboard.writeText(value).then(
    () => toast.success('Copied'),
    () => toast.error('Could not copy to the clipboard'),
  )
}
