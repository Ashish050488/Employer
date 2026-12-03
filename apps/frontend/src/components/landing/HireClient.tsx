// FILE: src/components/landing/HireClient.tsx
// The product homepage. Rhythm: hero (on ink, with the ranked kanban) → six
// proof cards → four steps → close on the ink again.
import LandingNav from './LandingNav';
import LandingFooter from './LandingFooter';
import ScrollMotion from './ScrollMotion';
import HireHero from './HireHero';
import HireFeatures from './HireFeatures';
import HireProcess from './HireProcess';
import HireFinal from './HireFinal';

export default function HireClient() {
  return (
    <div className="hm-root">
      <ScrollMotion scope=".hm-root" />
      <LandingNav />
      <HireHero />
      <HireFeatures />
      <HireProcess />
      <div className="hm-final-wrap">
        <HireFinal />
        <LandingFooter />
      </div>
    </div>
  );
}
