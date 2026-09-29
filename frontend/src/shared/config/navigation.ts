import {
  Eye,
  FolderOpen,
  LayoutDashboard,
  Network,
  ScanSearch,
  Settings,
  Share2,
  type LucideIcon,
} from 'lucide-react'

/** One primary destination, shared by the sidebar and the command palette. */
export interface NavItem {
  title: string
  path: string
  icon: LucideIcon
  /** Extra words the command palette matches on. */
  keywords: readonly string[]
}

export const primaryNavigation: readonly NavItem[] = [
  { title: 'Dashboard', path: '/dashboard', icon: LayoutDashboard, keywords: ['home', 'overview'] },
  { title: 'Cases', path: '/cases', icon: FolderOpen, keywords: ['investigations', 'evidence'] },
  {
    title: 'Graph',
    path: '/graph',
    icon: Share2,
    keywords: ['knowledge graph', 'entities', 'links', 'network'],
  },
  {
    title: 'Quick Check',
    path: '/quick-check',
    icon: ScanSearch,
    keywords: ['scan', 'message', 'url'],
  },
  { title: 'Watchlist', path: '/watchlist', icon: Eye, keywords: ['identifiers', 'flagged'] },
  {
    title: 'Campaigns',
    path: '/campaigns',
    icon: Network,
    keywords: ['clusters', 'linked cases', 'shared identifiers'],
  },
  { title: 'Settings', path: '/settings', icon: Settings, keywords: ['health', 'integrations'] },
]
