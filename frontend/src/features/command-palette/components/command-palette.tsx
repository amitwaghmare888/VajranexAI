import { Moon, Sun } from 'lucide-react'
import { useNavigate } from 'react-router'

import { primaryNavigation } from '@/shared/config/navigation'
import { useTheme } from '@/shared/lib/theme'
import {
  Command,
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
} from '@/shared/ui/command'

interface CommandPaletteProps {
  open: boolean
  onOpenChange: (open: boolean) => void
}

/** Global Ctrl/Cmd+K palette: jump to a page or run a global action. */
export function CommandPalette({ open, onOpenChange }: CommandPaletteProps) {
  const navigate = useNavigate()
  const { theme, toggleTheme } = useTheme()

  const run = (action: () => void) => {
    onOpenChange(false)
    action()
  }

  return (
    <CommandDialog
      open={open}
      onOpenChange={onOpenChange}
      title="Command palette"
      description="Jump to a page or run a command"
    >
      <Command>
        <CommandInput placeholder="Type a command or search…" />
        <CommandList>
          <CommandEmpty>No results found.</CommandEmpty>
          <CommandGroup heading="Go to">
            {primaryNavigation.map(({ title, path, icon: Icon, keywords }) => (
              <CommandItem
                key={path}
                value={title}
                keywords={[...keywords]}
                onSelect={() => {
                  run(() => void navigate(path))
                }}
              >
                <Icon aria-hidden />
                {title}
              </CommandItem>
            ))}
          </CommandGroup>
          <CommandSeparator />
          <CommandGroup heading="Actions">
            <CommandItem
              value="Toggle theme"
              keywords={['dark', 'light', 'appearance']}
              onSelect={() => {
                run(toggleTheme)
              }}
            >
              {theme === 'dark' ? <Sun aria-hidden /> : <Moon aria-hidden />}
              Switch to {theme === 'dark' ? 'light' : 'dark'} theme
            </CommandItem>
          </CommandGroup>
        </CommandList>
      </Command>
    </CommandDialog>
  )
}
