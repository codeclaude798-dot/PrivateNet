import clsx from 'clsx'
import type { TableColumn } from '../../types'
import { LoadingSpinner } from './LoadingSpinner'

interface TableProps<T extends { id?: number | string }> {
  columns: TableColumn<T>[]
  data: T[]
  loading?: boolean
  emptyMessage?: string
  keyExtractor?: (row: T, index: number) => string | number
}

function SkeletonRow({ cols }: { cols: number }) {
  return (
    <tr className="border-b border-primary-700/40">
      {Array.from({ length: cols }).map((_, i) => (
        <td key={i} className="px-4 py-3">
          <div className="h-4 w-full animate-pulse rounded bg-primary-700/60" />
        </td>
      ))}
    </tr>
  )
}

export function Table<T extends { id?: number | string }>({
  columns,
  data,
  loading = false,
  emptyMessage = 'No data available.',
  keyExtractor,
}: TableProps<T>) {
  return (
    <div className="w-full overflow-x-auto rounded-xl border border-primary-700/60">
      <table className="min-w-full divide-y divide-primary-700/50">
        <thead className="bg-primary-800/60">
          <tr>
            {columns.map((col) => (
              <th
                key={String(col.key)}
                scope="col"
                className={clsx(
                  'px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-slate-400',
                  col.className,
                )}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-primary-700/30 bg-primary-900/20">
          {loading ? (
            Array.from({ length: 5 }).map((_, i) => (
              <SkeletonRow key={i} cols={columns.length} />
            ))
          ) : data.length === 0 ? (
            <tr>
              <td
                colSpan={columns.length}
                className="px-4 py-10 text-center text-sm text-slate-500"
              >
                {emptyMessage}
              </td>
            </tr>
          ) : (
            data.map((row, index) => {
              const key = keyExtractor
                ? keyExtractor(row, index)
                : (row.id ?? index)
              return (
                <tr
                  key={key}
                  className="transition-colors hover:bg-primary-700/20"
                >
                  {columns.map((col) => (
                    <td
                      key={String(col.key)}
                      className={clsx('px-4 py-3 text-sm text-slate-300', col.className)}
                    >
                      {col.render
                        ? col.render(row)
                        : String(row[col.key as keyof T] ?? '—')}
                    </td>
                  ))}
                </tr>
              )
            })
          )}
        </tbody>
      </table>

      {loading && (
        <div className="flex justify-center py-2">
          <LoadingSpinner size="sm" className="text-accent-400" />
        </div>
      )}
    </div>
  )
}

export default Table
