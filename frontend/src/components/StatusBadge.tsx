import {
  Ban,
  CircleCheck,
  Eye,
  FileOutput,
  Hourglass,
  Inbox,
  type LucideIcon,
  MessageCircleQuestion,
  ScanText,
} from 'lucide-react'

import type { InvoiceStatus } from '../api/client'

const NEUTRAL = 'bg-tint text-navy'
const CHECK = 'bg-check-tint text-check'

const STYLES: Record<InvoiceStatus, [LucideIcon, string]> = {
  received: [Inbox, NEUTRAL],
  reading: [ScanText, NEUTRAL],
  review: [Eye, CHECK],
  in_approval: [Hourglass, NEUTRAL],
  query: [MessageCircleQuestion, CHECK],
  approved: [CircleCheck, 'bg-ok-tint text-ok'],
  exported: [FileOutput, 'bg-paper text-muted'],
  rejected: [Ban, 'bg-stop-tint text-stop'],
}

export function StatusBadge({ status, label }: { status: InvoiceStatus; label: string }) {
  const [Icon, colors] = STYLES[status]
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-sm font-semibold whitespace-nowrap ${colors}`}
    >
      <Icon size={15} aria-hidden />
      {label}
    </span>
  )
}
