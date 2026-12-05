// FILE: src/components/factory/tasks/TestListCard.tsx
// fail_to_pass tests (must flip from failing to passing) and a sample of the
// pass_to_pass regression tests.
export default function TestListCard({ failToPass, passToPassSample, passToPassCount }: {
  failToPass: string[]; passToPassSample: string[]; passToPassCount: number;
}) {
  return (
    <section className="fx-card" aria-labelledby="tests-heading">
      <div className="fx-card-header">
        <h2 id="tests-heading" className="fx-card-title">Tests</h2>
        <span className="fx-faint fx-mono" style={{ fontSize: 11 }}>{failToPass.length} f2p · {passToPassCount} p2p</span>
      </div>
      <div className="fx-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div>
          <div className="fx-eyebrow" style={{ marginBottom: 8 }}>fail_to_pass</div>
          <ul className="ui-stagger" style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 6 }}>
            {failToPass.map((testId) => (
              <li key={testId} className="fx-mono" style={{ fontSize: 11.5, overflowWrap: 'anywhere', display: 'flex', gap: 8 }}>
                <span style={{ color: 'var(--fx-success)' }} aria-hidden>●</span>{testId.split('::').pop()}
              </li>
            ))}
          </ul>
        </div>
        {passToPassCount > 0 && (
          <details>
            <summary className="fx-eyebrow" style={{ cursor: 'pointer' }}>pass_to_pass sample ({passToPassSample.length} of {passToPassCount})</summary>
            <ul style={{ listStyle: 'none', margin: '8px 0 0', padding: 0, display: 'flex', flexDirection: 'column', gap: 4 }}>
              {passToPassSample.map((testId) => <li key={testId} className="fx-mono fx-muted" style={{ fontSize: 11, overflowWrap: 'anywhere' }}>{testId}</li>)}
            </ul>
          </details>
        )}
      </div>
    </section>
  );
}
