import { Link } from 'react-router'

import { useSuppliers } from '../api/hooks'
import { Empty, Loaded, PageTitle } from '../components/ui'
import { formatIban, formatMoney, plural } from '../lib/format'

export function SuppliersPage() {
  const suppliers = useSuppliers()
  return (
    <>
      <PageTitle>Lieferanten</PageTitle>
      <Loaded query={suppliers}>
        {(data) =>
          data.length === 0 ? (
            <Empty title="Noch keine Lieferanten" />
          ) : (
            <ul className="divide-y divide-line rounded-xl border border-line">
              {data.map((supplier) => (
                <li
                  key={supplier.id}
                  className="grid gap-x-6 gap-y-1 px-5 py-4 md:grid-cols-[1.3fr_1fr_12rem] md:items-center"
                >
                  <div>
                    <p className="font-semibold">{supplier.name}</p>
                    <p className="text-sm text-muted">
                      {[supplier.category, supplier.city].filter(Boolean).join(', ')}
                    </p>
                  </div>
                  <div className="tabular text-sm text-muted">
                    {supplier.ibans.map((iban) => (
                      <p key={iban}>{formatIban(iban)}</p>
                    ))}
                  </div>
                  <div className="md:text-right">
                    <p className="tabular font-semibold">{formatMoney(supplier.open_total)} offen</p>
                    <Link
                      to={`/rechnungen?suche=${encodeURIComponent(supplier.name)}`}
                      className="text-sm font-semibold text-link hover:underline"
                    >
                      {plural(supplier.invoice_count, 'Rechnung', 'Rechnungen')} ansehen
                    </Link>
                  </div>
                </li>
              ))}
            </ul>
          )
        }
      </Loaded>
    </>
  )
}
