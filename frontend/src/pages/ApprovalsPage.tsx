import { useMyApprovals } from '../api/approvals'
import { InvoiceRows } from '../components/InvoiceRows'
import { Empty, Loaded, PageTitle } from '../components/ui'

export function ApprovalsPage() {
  const approvals = useMyApprovals()
  return (
    <>
      <PageTitle>Freigaben</PageTitle>
      <Loaded query={approvals}>
        {(data) =>
          data.length === 0 ? (
            <Empty title="Alles erledigt">Gerade wartet keine Rechnung auf Ihre Freigabe.</Empty>
          ) : (
            <>
              <p className="mb-3 text-muted">
                {data.length === 1 ? 'Eine Rechnung wartet' : `${data.length} Rechnungen warten`} auf Ihre
                Entscheidung, die dringendste zuerst.
              </p>
              <InvoiceRows invoices={data} />
            </>
          )
        }
      </Loaded>
    </>
  )
}
