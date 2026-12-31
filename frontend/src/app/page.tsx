import { ApiStatus } from "@/components/api-status";
import { CoreServices } from "@/components/core-services";
import { WalletScreening } from "@/components/wallet-screening";
import { TronUsdtCheck } from "@/components/tron-usdt-check";
import { EthereumUsdtCheck } from "@/components/ethereum-usdt-check";
import { EthereumIngestion } from "@/components/ethereum-ingestion";

const navigation = [
  { label: "Overview", active: true, icon: "◫" },
  { label: "Wallet screening", active: false, icon: "⌕" },
  { label: "Investigations", active: false, icon: "◎" },
  { label: "Graph explorer", active: false, icon: "⌘" },
  { label: "Grey zone queue", active: false, icon: "◇" },
  { label: "Sanctions sources", active: false, icon: "▤" },
  { label: "Cases & evidence", active: false, icon: "▣" },
];

const systemCards = [
  { label: "Wallet screening", value: "Available", note: "Ethereum · direct address", icon: "⌕" },
  { label: "Open investigations", value: "—", note: "Graph investigation not implemented", icon: "◎" },
  { label: "Sanctions data", value: "Instance-based", note: "Coverage is shown with each screening result", icon: "▤" },
  { label: "Review queue", value: "—", note: "Case workflow not implemented", icon: "◇" },
];

export default function Home() {
  return (
    <main className="workspace">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><span /></div>
          <div>
            <div className="brand-name">CHAINSHIELD</div>
            <div className="brand-subtitle">AI · RISK INTELLIGENCE</div>
          </div>
        </div>

        <div className="workspace-label">WORKSPACE</div>
        <div className="tenant-switcher">
          <div className="tenant-avatar">D</div>
          <div className="tenant-copy"><strong>Demo workspace</strong><span>Local environment</span></div>
          <span className="chevron">⌄</span>
        </div>

        <nav className="navigation" aria-label="Main navigation">
          <div className="nav-section-label">INVESTIGATE</div>
          {navigation.slice(0, 5).map((item) => (
            <div className={`nav-item ${item.active ? "nav-item--active" : "nav-item--disabled"}`} key={item.label} aria-disabled={!item.active}>
              <span className="nav-icon">{item.icon}</span><span>{item.label}</span>
              {!item.active && <span className="soon">SOON</span>}
            </div>
          ))}
          <div className="nav-section-label nav-section-label--spaced">INTELLIGENCE</div>
          {navigation.slice(5).map((item) => (
            <div className="nav-item nav-item--disabled" key={item.label} aria-disabled="true">
              <span className="nav-icon">{item.icon}</span><span>{item.label}</span><span className="soon">SOON</span>
            </div>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="environment-card"><span className="environment-dot" /><div><strong>LOCAL INSTANCE</strong><span>Self-hosted deployment</span></div></div>
          <div className="user-card"><div className="user-avatar">A</div><div><strong>Administrator</strong><span>Local operator</span></div><span className="more">···</span></div>
        </div>
      </aside>

      <section className="main-panel">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><b>/</b><strong>Overview</strong></div>
          <div className="topbar-right"><span className="instance-badge">DEVELOPMENT</span><ApiStatus /><button className="icon-button" aria-label="Notifications" disabled>♧</button></div>
        </header>

        <div className="content">
          <section className="page-heading">
            <div><div className="eyebrow">COMMAND CENTER <span>·</span> PHASE 2B</div><h1>Overview</h1><p className="page-description">Local multi-chain wallet screening and issuer-status workspace.</p></div>
            <div className="heading-actions"><button className="button button--quiet" disabled>Export report</button><button className="button button--primary" disabled>New investigation <span>＋</span></button></div>
          </section>

          <section className="notice-panel" aria-label="Screening status">
            <div className="notice-icon">◈</div>
            <div className="notice-copy"><strong>Screening engine foundation</strong><p>Ethereum direct-address screening plus Ethereum and TRON USDT issuer-status checks are enabled. The OFAC SDN import workflow is available. Screening coverage depends on the official snapshots imported and activated in this instance. Graph exposure and investigations are not implemented yet.</p></div>
            <span className="notice-tag">PHASE 2B</span>
          </section>

          <WalletScreening />
          <EthereumUsdtCheck />
          <TronUsdtCheck />
          <EthereumIngestion />

          <section className="metrics-grid" aria-label="Workspace metrics">
            {systemCards.map((card) => (
              <article className="metric-card" key={card.label}>
                <div className="metric-card-top"><span>{card.label}</span><span className="metric-icon">{card.icon}</span></div>
                <div className="metric-value">{card.value}</div>
                <div className="metric-note">{card.note}</div>
              </article>
            ))}
          </section>

          <section className="lower-grid">
            <article className="panel-card activity-card">
              <div className="panel-heading"><div><h2>Recent activity</h2><p>Recorded workspace events</p></div><span className="subtle-label">LAST 24 HOURS</span></div>
              <div className="empty-state"><div className="empty-icon">⌁</div><strong>No activity recorded</strong><p>The activity feed is not connected yet. Wallet screening audit records are stored in PostgreSQL.</p></div>
            </article>
            <article className="panel-card services-card">
              <div className="panel-heading"><div><h2>Core services</h2><p>Local dependency status</p></div><span className="live-label"><i /> LIVE CHECK</span></div>
              <div className="service-row"><div className="service-symbol service-symbol--api">A</div><div className="service-copy"><strong>API service</strong><span>FastAPI · localhost:8010</span></div><span className="service-state">LIVENESS</span></div>
              <CoreServices />
            </article>
          </section>

          <footer className="footer"><span>CHAINSHIELD AI <b>·</b> LOCAL-FIRST INVESTIGATION PLATFORM</span><span>OFAC SDN DATA: INSTANCE-DEPENDENT <b>·</b> BUILD 0.4.0</span></footer>
        </div>
      </section>
    </main>
  );
}
