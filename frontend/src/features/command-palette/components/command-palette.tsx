import { Moon, PanelLeft, Sun } from 'lucide-react'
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
  CommandShortcut,
} from '@/shared/ui/command'
import { Kbd } from '@/shared/ui/kbd'
import { useSidebar } from '@/shared/ui/sidebar'

interface CommandPaletteProps {
  open: boolean
  onOpenChange: (open: boolean) => void
}

/** Global Ctrl/Cmd+K palette (DESIGN.md: centred 640px, translucent, grouped results). */
export function CommandPalette({ open, onOpenChange }: CommandPaletteProps) {
  const navigate = useNavigate()
  const { theme, toggleTheme } = useTheme()
  const { toggleSidebar } = useSidebar()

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
      className="sm:max-w-160"
    >
      <Command>
        <CommandInput placeholder="Search pages and commands…" />
        <CommandList className="max-h-90">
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
              value="Toggle sidebar"
              keywords={['collapse', 'expand', 'navigation']}
              onSelect={() => {
                run(toggleSidebar)
              }}
            >
              <PanelLeft aria-hidden />
              Toggle sidebar
              <CommandShortcut>Ctrl B</CommandShortcut>
            </CommandItem>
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
        <div
          aria-hidden
          className="flex items-center gap-4 border-t px-3 py-2 text-xs text-muted-foreground"
        >
          <span className="flex items-center gap-1.5">
            <Kbd>↑</Kbd>
            <Kbd>↓</Kbd>
            Navigate
          </span>
          <span className="flex items-center gap-1.5">
            <Kbd>Enter</Kbd>
            Open
          </span>
          <span className="flex items-center gap-1.5">
            <Kbd>Esc</Kbd>
            Close
          </span>
        </div>
      </Command>
    </CommandDialog>
  )
}
