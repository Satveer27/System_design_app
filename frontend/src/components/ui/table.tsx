import * as React from "react"
import { cn } from "@/lib/utils"

const CaptionIdContext = React.createContext<string | undefined>(undefined)

/** True while the table is wider than its container, so that it scrolls. */
function useScrolls() {
  const containerRef = React.useRef<HTMLDivElement>(null)
  const [scrolls, setScrolls] = React.useState(false)

  React.useEffect(() => {
    const container = containerRef.current
    const table = container?.querySelector("table")
    if (!container || !table) {
      return
    }
    const update = () => setScrolls(container.scrollWidth - container.clientWidth > 1)
    const observer = new ResizeObserver(update)
    observer.observe(container)
    observer.observe(table)
    update()
    return () => observer.disconnect()
  }, [])

  return { containerRef, scrolls }
}

/** The table in a container that scrolls sideways. While it scrolls, the container is a keyboard stop named by the table's caption. */
function Table({ className, ...props }: React.ComponentProps<"table">) {
  const { containerRef, scrolls } = useScrolls()
  const captionId = React.useId()

  return (
    <CaptionIdContext value={captionId}>
      <div
        ref={containerRef}
        data-slot="table-container"
        role={scrolls ? "region" : undefined}
        aria-labelledby={scrolls ? captionId : undefined}
        tabIndex={scrolls ? 0 : undefined}
        className="relative w-full overflow-x-auto focus-visible:outline-2 focus-visible:outline-offset-3 focus-visible:outline-ring"
      >
        <table
          data-slot="table"
          className={cn("w-full caption-bottom text-sm", className)}
          {...props}
        />
      </div>
    </CaptionIdContext>
  )
}

function TableHeader({ className, ...props }: React.ComponentProps<"thead">) {
  return (
    <thead
      data-slot="table-header"
      className={cn("[&_tr]:border-b [&_tr]:border-divider", className)}
      {...props}
    />
  )
}

function TableBody({ className, ...props }: React.ComponentProps<"tbody">) {
  return (
    <tbody
      data-slot="table-body"
      className={cn("[&_tr:last-child]:border-0", className)}
      {...props}
    />
  )
}

function TableFooter({ className, ...props }: React.ComponentProps<"tfoot">) {
  return (
    <tfoot
      data-slot="table-footer"
      className={cn(
        "border-t bg-muted/50 font-medium [&>tr]:last:border-b-0",
        className
      )}
      {...props}
    />
  )
}

function TableRow({ className, ...props }: React.ComponentProps<"tr">) {
  return (
    <tr
      data-slot="table-row"
      className={cn(
        "border-b border-divider transition-colors hover:bg-muted/50 has-aria-expanded:bg-muted/50 data-[state=selected]:bg-popover",
        className
      )}
      {...props}
    />
  )
}

function TableHead({ className, ...props }: React.ComponentProps<"th">) {
  return (
    <th
      data-slot="table-head"
      className={cn(
        "h-10 px-2 text-left align-middle font-mono text-[10px] font-normal tracking-[0.08em] whitespace-nowrap text-faint uppercase [&:has([role=checkbox])]:pr-0 [&>[role=checkbox]]:translate-y-[2px]",
        className
      )}
      {...props}
    />
  )
}

function TableCell({ className, ...props }: React.ComponentProps<"td">) {
  return (
    <td
      data-slot="table-cell"
      className={cn(
        "h-11 p-2 align-middle whitespace-nowrap [&:has([role=checkbox])]:pr-0 [&>[role=checkbox]]:translate-y-[2px]",
        className
      )}
      {...props}
    />
  )
}

function TableCaption({
  className,
  ...props
}: React.ComponentProps<"caption">) {
  const id = React.use(CaptionIdContext)

  return (
    <caption
      id={id}
      data-slot="table-caption"
      className={cn("mt-4 text-sm text-muted-foreground", className)}
      {...props}
    />
  )
}

export {
  Table,
  TableHeader,
  TableBody,
  TableFooter,
  TableHead,
  TableRow,
  TableCell,
  TableCaption,
}
