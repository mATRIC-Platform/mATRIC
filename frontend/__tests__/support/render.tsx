/**
 * Helpers for rendering page components in tests.
 *
 * Pages are defined as routes, so they carry a Route object rather than a
 * default export, and they expect a router and a query client to be present.
 * These helpers supply both, so a test can render a page the way a visitor
 * meets it.
 */
import { ChakraProvider } from "@chakra-ui/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render } from "@testing-library/react"
import type { ReactElement } from "react"

export const renderPage = (ui: ReactElement) => {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <ChakraProvider>{ui}</ChakraProvider>
    </QueryClientProvider>,
  )
}
