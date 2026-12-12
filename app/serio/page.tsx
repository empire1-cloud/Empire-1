import type { Metadata } from 'next';
import PublicPageShell from '@/components/public/PublicPageShell';

export const metadata: Metadata = {
  title: 'SERIO — Approval and receipts for AI agents · Empire-1',
  description:
    'AI proposes. Humans decide. Every run leaves a receipt. SERIO puts an approval step and a receipt behind every consequential action your AI agents take.',
};

const steps: [string, string][] = [
  ['Agent proposes', 'Your AI agent prepares the action: a payment, a customer email, a post, a deploy.'],
  ['SERIO holds it', 'Anything consequential stops. Nothing goes out on the agent’s say-so.'],
  ['A person or policy decides', 'The right person approves or rejects it, or a rule you set decides.'],
  ['Every run leaves a receipt', 'What was attempted, what actually happened, and whether it was checked.'],
];

const gated = [
  'Money — payments, invoices, payouts',
  'Customers — anything sent to a customer, prospect, or investor',
  'Publishing — posts, campaigns, public pages',
  'Control — permissions, ownership, deployment, deletion',
];

const forWho = [
  'Teams letting AI agents send emails, move money, or post on their behalf',
  'Operators who need to show who approved what, and when',
  'Creators and platforms where rights and payouts must be provable',
];

export default function SerioPage() {
  return (
    <PublicPageShell>
      <style>{`
        .serio-hero{padding-bottom:64px}
        .serio-hero h1{max-width:15ch}
        .serio-cta{display:flex;gap:12px;flex-wrap:wrap;margin-top:30px}
        .serio-steps{margin:28px 0 0;padding:0;list-style:none;border-top:1px solid var(--line-strong);counter-reset:s}
        .serio-steps li{display:flex;gap:20px;align-items:baseline;padding:18px 0;border-bottom:1px solid var(--line);counter-increment:s}
        .serio-steps li::before{content:counter(s,decimal-leading-zero);flex:0 0 34px;font:11px 'JetBrains Mono',monospace;color:var(--gold)}
        .serio-steps b{display:block;font-size:16px;color:#fff;margin-bottom:4px}
        .serio-steps span{font-size:14px;line-height:1.55;color:#b9b9c0}
        .serio-list{margin:28px 0 0;padding:0;list-style:none;border-top:1px solid var(--line)}
        .serio-list li{display:flex;align-items:baseline;padding:15px 0;border-bottom:1px solid var(--line);font-size:15px;line-height:1.5;color:#e6e6ea}
        .serio-list li::before{content:'HOLD';flex:0 0 62px;font:10px 'JetBrains Mono',monospace;letter-spacing:.1em;color:#e6007a}
        .serio-list.who li::before{content:'→';color:var(--gold);font-size:13px}
      `}</style>

      <section className="hero wrap serio-hero">
        <div className="eyebrow">EMPIRE-1 · SERIO</div>
        <h1>AI proposes. Humans decide. Every run leaves a receipt.</h1>
        <p>
          SERIO puts an approval step in front of every action your AI agents take that matters, and a receipt behind it.
          Your agents keep the speed. You keep the say.
        </p>
        <div className="serio-cta">
          <a className="btn btn-primary" href="mailto:manda@empire1.cloud?subject=SERIO">
            Talk to us →
          </a>
          <a className="btn btn-ghost" href="#how">
            How it works ↓
          </a>
        </div>
      </section>

      <section className="section">
        <div className="wrap">
          <div className="eyebrow">THE PROBLEM</div>
          <h2>Agents act faster than anyone can check.</h2>
          <p>
            AI agents can now pay invoices, email customers, publish, and change systems. When one gets it wrong, most teams
            can&apos;t say who approved it, or whether anyone did. SERIO closes that gap.
          </p>
        </div>
      </section>

      <section className="section" id="how">
        <div className="wrap">
          <div className="eyebrow">HOW IT WORKS</div>
          <h2>Four steps between an idea and an action.</h2>
          <ol className="serio-steps">
            {steps.map(([title, body]) => (
              <li key={title}>
                <div>
                  <b>{title}</b>
                  <span>{body}</span>
                </div>
              </li>
            ))}
          </ol>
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
          <div className="eyebrow">WHO IT&apos;S FOR</div>
          <h2>Anyone putting AI to work on things that can&apos;t be undone.</h2>
          <ul className="serio-list who">
            {forWho.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      </section>

      <section className="section">
        <div className="wrap">
          <div className="eyebrow">BUILT FIRST FOR CREATORS</div>
          <h2>The creator comes first.</h2>
          <p>
            We&apos;re starting with music. When a creator&apos;s work is used or paid out, the same rule applies: approved first,
            receipted after. Lyrica handles rights and provenance; Archisynapse handles the money.
          </p>
        </div>
      </section>

      <section className="section">
        <div className="wrap">
          <div className="eyebrow">GET STARTED</div>
          <h2>Put your agents behind SERIO.</h2>
          <p>Tell us what your agents do today, and we&apos;ll show you where approvals and receipts belong.</p>
          <div className="serio-cta">
            <a className="btn btn-primary" href="mailto:manda@empire1.cloud?subject=SERIO">
              Talk to us →
            </a>
          </div>
        </div>
      </section>
    </PublicPageShell>
  );
}
