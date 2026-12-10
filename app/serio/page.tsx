import type { Metadata } from 'next';
import PublicPageShell from '@/components/public/PublicPageShell';

export const metadata: Metadata = {
  title: 'SERIO — Approval and receipts for AI agents · Empire-1',
  description:
    'AI proposes. Humans decide. Every run leaves a receipt. SERIO is the Empire-1 approval and receipt layer for consequential AI agent actions.',
};

const lifecycle = ['Proposed', 'Authorized', 'Executed', 'Receipted', 'Verified'];

const gated = [
  'Moving money — payments, invoices, payouts',
  'Outreach — anything sent to a customer, prospect, or investor',
  'Publishing — posts, campaigns, public pages',
  'Permissions, ownership, deployment, deletion',
];

// Evidence-state labels follow Empire-1 doctrine. Do not move a row up a tier
// without new verification evidence.
const evidence: [string, string, string, string][] = [
  [
    'Approval gate',
    'Built · tested',
    'built',
    'Agent tasks touching money, outreach, publishing, or investor and customer contact halt until a person approves. 18 automated tests pass. Not yet verified in production.',
  ],
  [
    'Run receipts',
    'Built · not yet live-verified',
    'built',
    'Every run records what was attempted, what happened, and whether verification ran.',
  ],
  [
    'Signed receipts',
    'Implemented as an option in Archisynapse',
    'partial',
    'Needs a deployment signing key and rotation rules before it is claimed live.',
  ],
  [
    'Founder-Approved Intent Tokens',
    'Named · not yet built',
    'named',
    'Scoped tokens that separate a suggestion from an authorization from an execution.',
  ],
];

export default function SerioPage() {
  return (
    <PublicPageShell>
      <style>{`
        .serio-hero{padding-bottom:64px}
        .serio-hero h1{max-width:15ch}
        .serio-life{margin-top:34px;display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;font:12px 'JetBrains Mono',monospace;letter-spacing:.08em;text-transform:uppercase;color:#c7c7cd}
        .serio-life b{color:var(--gold);font-weight:600}
        .serio-life i{font-style:normal;color:var(--muted)}
        .serio-list{margin:28px 0 0;padding:0;list-style:none;border-top:1px solid var(--line)}
        .serio-list li{display:flex;align-items:baseline;padding:15px 0;border-bottom:1px solid var(--line);font-size:15px;line-height:1.5;color:#e6e6ea}
        .serio-list li::before{content:'HOLD';flex:0 0 62px;font:10px 'JetBrains Mono',monospace;letter-spacing:.1em;color:#e6007a}
        .serio-ev{margin-top:28px;border-top:1px solid var(--line-strong)}
        .serio-ev-row{display:grid;grid-template-columns:.8fr .9fr 1.6fr;gap:18px;padding:16px 0;border-bottom:1px solid var(--line);font-size:13px;line-height:1.55}
        .serio-ev-row b{font:12px 'JetBrains Mono',monospace;color:#fff}
        .serio-ev-row span{font:11px 'JetBrains Mono',monospace;letter-spacing:.04em;text-transform:uppercase}
        .serio-ev-row span.built{color:var(--gold)}
        .serio-ev-row span.partial{color:#007aff}
        .serio-ev-row span.named{color:var(--muted)}
        .serio-ev-row small{color:#b9b9c0;font-size:13px}
        .serio-note{margin-top:26px;padding:4px 0 4px 20px;border-left:2px solid var(--gold)}
        .serio-note p{margin:0!important;max-width:none!important;font-size:14px!important}
        .serio-founder{margin-top:18px;font:13px 'JetBrains Mono',monospace;line-height:1.9;color:#c7c7cd}
        .serio-founder b{color:var(--gold);font-weight:500}
        .serio-links{display:flex;gap:12px;flex-wrap:wrap;margin-top:30px}
        @media(max-width:800px){.serio-ev-row{grid-template-columns:1fr;gap:6px}}
      `}</style>

      <section className="hero wrap serio-hero">
        <div className="eyebrow">EMPIRE-1 · SERIO</div>
        <h1>AI proposes. Humans decide. Every run leaves a receipt.</h1>
        <p>
          SERIO is the approval and receipt layer for AI agents. When an agent tries something that matters, it stops until an
          authorized person or policy says yes. Then it leaves a record of what was attempted, what actually happened, and
          whether it was checked.
        </p>
        <div className="serio-life" aria-label="Action lifecycle">
          {lifecycle.map((step, i) => (
            <span key={step}>
              <b>{step}</b>
              {i < lifecycle.length - 1 && <i> →</i>}
            </span>
          ))}
        </div>
      </section>

      <section className="section">
        <div className="wrap">
          <div className="eyebrow">WHAT STOPS FOR APPROVAL</div>
          <h2>Nothing consequential runs on the agent&apos;s say-so.</h2>
          <ul className="serio-list">
            {gated.map((g) => (
              <li key={g}>{g}</li>
            ))}
          </ul>
        </div>
      </section>

      <section className="section">
        <div className="wrap">
          <div className="eyebrow">FIRST PROOF · CREATOR-OWNED MUSIC</div>
          <h2>The creator comes first.</h2>
          <p>
            Empire-1 is starting with music. Lyrica is the creator-facing layer for rights and provenance; Archisynapse is the
            money path. Creator → Rights → Provenance → Proof → Use → Economics → Creator. Every step that touches a
            creator&apos;s work or money runs through the same rule: approved first, receipted after.
          </p>
        </div>
      </section>

      <section className="section">
        <div className="wrap">
          <div className="eyebrow">EVIDENCE BEFORE CLAIMS</div>
          <h2>What exists, and what still has to be proved.</h2>
          <div className="serio-ev">
            {evidence.map(([area, state, tier, detail]) => (
              <div className="serio-ev-row" key={area}>
                <b>{area}</b>
                <span className={tier}>{state}</span>
                <small>{detail}</small>
              </div>
            ))}
          </div>
          <div className="serio-note">
            <p>
              <strong>No invented traction.</strong> This page lists no revenue, customer, or user numbers. Status labels
              change only when new verification exists.
            </p>
          </div>
        </div>
      </section>

      <section className="section">
        <div className="wrap">
          <div className="eyebrow">FOUNDER · RAISE</div>
          <h2>Pre-seed. Raising $2M on a SAFE.</h2>
          <div className="serio-founder">
            <b>Manda Mora</b> — solo technical founder
            <br />
            San Bernardino, California
            <br />
            manda@empire1.cloud
          </div>
          <div className="serio-links">
            <a className="btn btn-primary" href="mailto:manda@empire1.cloud?subject=SERIO%20%E2%80%94%20intro">
              Talk to the founder →
            </a>
            <a className="btn btn-ghost" href="https://github.com/empire1-cloud/empire-1" target="_blank" rel="noreferrer">
              Inspect the code ↗
            </a>
            <a className="btn btn-ghost" href="/archisynapse">
              Archisynapse proof →
            </a>
          </div>
        </div>
      </section>
    </PublicPageShell>
  );
}
