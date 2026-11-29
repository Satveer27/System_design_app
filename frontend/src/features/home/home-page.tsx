import { StartSection } from './start-section'
import { WhyOnePage } from './why-one-page'

export function HomePage() {
  return (
    <>
      <h1 className="sr-only">FPL Analytics</h1>
      <WhyOnePage />
      <StartSection />
    </>
  )
}
