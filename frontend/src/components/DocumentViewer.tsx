import { Download, FileCode2 } from 'lucide-react'
import { useEffect, useRef } from 'react'

import type { FieldInfo, InvoiceDetail } from '../api/invoices'

/** Der Beleg als Bild je Seite. Die Fundstelle des gewählten Feldes ist hervorgehoben. */
export function DocumentViewer({
  invoice,
  active,
}: {
  invoice: InvoiceDetail
  active: FieldInfo | undefined
}) {
  const highlight = useRef<HTMLDivElement>(null)
  const document = invoice.document
  const box = active?.box ?? null

  useEffect(() => {
    highlight.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [box])

  if (!document) return null
  const pages = Math.max(document.page_sizes.length, 1)

  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-sm">
        <span className="flex items-center gap-1.5 text-muted">
          {document.is_generated_view && <FileCode2 size={16} aria-hidden />}
          {document.is_generated_view
            ? 'E-Rechnung, zur Ansicht als Seite dargestellt'
            : document.filename}
        </span>
        <a
          href={`/api/invoices/${invoice.id}/original/`}
          className="inline-flex min-h-10 items-center gap-1.5 font-semibold text-link hover:underline"
        >
          <Download size={16} aria-hidden />
          Original herunterladen
        </a>
      </div>
      <div className="grid gap-3">
        {Array.from({ length: pages }, (_, index) => {
          const [width = 595, height = 842] = document.page_sizes[index] ?? []
          const number = index + 1
          return (
            <div
              key={number}
              className="relative overflow-hidden rounded-md bg-white shadow-[0_1px_3px_rgb(15_45_87/0.18)]"
              style={{ aspectRatio: `${width} / ${height}` }}
            >
              <img
                src={`/api/invoices/${invoice.id}/pages/${number}/`}
                alt={`Seite ${number} der Rechnung`}
                className="size-full"
              />
              {box && box.page === number && (
                <div
                  ref={highlight}
                  aria-hidden
                  className="pointer-events-none absolute rounded-sm bg-[#3d7be0]/25 ring-2 ring-[#3d7be0]"
                  style={{
                    left: `calc(${box.x * 100}% - 3px)`,
                    top: `calc(${box.y * 100}% - 3px)`,
                    width: `calc(${box.width * 100}% + 6px)`,
                    height: `calc(${box.height * 100}% + 6px)`,
                  }}
                />
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
