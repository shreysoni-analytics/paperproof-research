import {ArrowDownToLine, ArrowDownRight, ArrowRight, ArrowUpRight, Plus} from 'lucide-react'
import {useEffect, useState} from 'react'
import {api} from './api'
import {countRate, precisionCounts} from './model'
import type {Metric, Research as Dataset} from './types'
import './Research.css'

const ARMS = ['default', 'screen', 'blanket', 'adaptive'] as const
type Arm = typeof ARMS[number]
const NAMES: Record<Arm, string> = {default: 'Default print', screen: 'Screen media', blanket: 'Blanket recovery', adaptive: 'Adaptive recovery'}
const METRICS = [
  {key: 'recovery', name: 'Missing required units recovered', symbol: '≥'},
  {key: 'excluded_restoration', name: 'Excluded units restored', symbol: '≤'},
  {key: 'retention', name: 'Baseline required units preserved', symbol: '≥'},
  {key: 'usable_links', name: 'Required usable links preserved', symbol: '≥'},
  {key: 'critical_layout', name: 'Critical issues vs reviewer reference', symbol: ''},
]
const SECTIONS = [
  ['tradeoff', 'Recovery trade-off'], ['design', 'Experiment design'],
  ['results', 'All outcomes'], ['verification', 'Verification'],
  ['cases', 'Archived cases'], ['limits', 'Limitations'],
]
const CASES = [
  {id: 'disclosure', code: 's07', title: 'Two hidden instructions made it to print', result: 'Selective recovery',
    description: 'The default export left two required instructions inside a closed disclosure. Opening only that section made both readable without restoring excluded content.', arms: ['default', 'adaptive'] as const},
  {id: 'tradeoff', code: 's09', title: 'Blanket recovery brought back more than the reader needed', result: 'Trade-off',
    description: 'Adaptive kept two excluded tabs out, but restored an excluded preference and recovered neither required Counter B unit. Whole-page recovery made the excluded tabs visible.', arms: ['default', 'blanket', 'adaptive'] as const},
  {id: 'overlay', code: 's10', title: 'Extractable text stayed hidden under an overlay', result: 'Known failure',
    description: 'The default and adaptive PDFs retained an overlay over the lot and receiver. Both required units were readable in the blanket export. The adaptive engine found no eligible candidate.', arms: ['default', 'blanket', 'adaptive'] as const},
]

const findMetric = (data: Dataset, key: string, arm: Arm, baseline: string) => data.metrics.find(row => row.metric === key && row.arm === arm && row.baseline === baseline)
const outcome = (data: Dataset, key: string, arm: Arm) => findMetric(data, key, arm, key === 'critical_layout' ? 'independent_reference_layout_review' : 'experimental_default')
const count = (row: Metric | undefined, separator = '/') => row && Number(row.denominator) > 0 ? `${row.numerator}${separator}${row.denominator}` : '—'
const numberText = (value: number) => new Intl.NumberFormat('en-US').format(value)
const goalText = (goal: typeof METRICS[number], data: Dataset) => goal.key === 'critical_layout' ? String(data.thresholds[goal.key]) : `${goal.symbol} ${Math.round(data.thresholds[goal.key] * 100)}%`

function Chart({data, name, label, note}: {data: Dataset; name: string; label: string; note: string}) {
  return <figure className="lab-chart" aria-label={label}>
    <figcaption><strong>{label}</strong><span>{note}</span></figcaption>
    <div className="lab-chart-axes" aria-hidden="true"><span>0%</span><span>50%</span><span>100%</span></div>
    {ARMS.map(arm => {
      const row = outcome(data, name, arm)
      const fraction = Number(row?.denominator) > 0 ? Number(row?.numerator) / Number(row?.denominator) : 0
      return <div className="lab-chart-row" key={arm} data-arm={arm}>
        <span>{NAMES[arm]}</span>
        <span className="lab-chart-track" aria-hidden="true"><i style={{width: `${fraction * 100}%`}}/></span>
        <strong>{count(row)}</strong>
      </div>
    })}
  </figure>
}

function Contents() {
  function jump(id: string) {
    const heading = document.getElementById(`research-${id}`)
    heading?.focus({preventScroll: true})
    heading?.scrollIntoView({block: 'start'})
  }
  return <aside className="lab-index">
    <nav aria-label="On this page">
      <div>In this report</div>
      {SECTIONS.map(([id, title]) => <button onClick={() => jump(id)} key={id}>{title}<ArrowDownRight size={13} aria-hidden="true"/></button>)}
    </nav>
  </aside>
}

export function Research() {
  const [data, setData] = useState<Dataset | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let active = true
    api<Dataset>('/api/research').then(value => {if (active) setData(value)})
      .catch(failure => {if (active) setError(failure.message)})
    return () => {active = false}
  }, [attempt])
  const retry = () => {setError(''); setAttempt(value => value + 1)}

  if (!data) return <main className="lab lab-loading"><h1>Research laboratory</h1>
    <p role={error ? 'alert' : 'status'}>{error || 'Loading the archived evaluation…'}</p>
    {error && <button className="lab-action" onClick={retry}>Try again <ArrowRight size={16}/></button>}
  </main>

  const reviewed = ARMS.reduce((total, arm) => total + Number(findMetric(data, 'reviewer_uncertain', arm, 'arm_summary')?.denominator ?? 0), 0)
  const adaptive = data.accuracy['all/adaptive']
  const [positive, knownPositiveCalls] = precisionCounts(adaptive)
  const coverage = [
    {name: 'Adaptive positive-decision precision', n: positive, d: knownPositiveCalls, note: 'Correct calls among positive decisions with a known reviewer outcome.'},
    {name: 'Recall including abstentions', n: positive, d: adaptive.review_present, note: 'Verified units among all aligned units the reviewer found present.'},
    {name: 'Abstention on aligned units', n: adaptive.engine_abstained, d: adaptive.aligned, note: 'Aligned units where the engine withheld a decision.'},
  ]
  const avoided = Number(outcome(data, 'excluded_restoration', 'blanket')?.numerator ?? 0) - Number(outcome(data, 'excluded_restoration', 'adaptive')?.numerator ?? 0)

  return <main className="lab">
    <header className="lab-masthead">
      <div className="lab-label"><span/> Research archive</div>
      <div className="lab-title-row">
        <div><h1>Research laboratory</h1><p className="lab-deck">What survives the move from webpage to PDF?</p></div>
        <a className="lab-action" href="/api/research/document/report.md">Read the experiment <ArrowUpRight size={17}/></a>
      </div>
    </header>
    <div className="lab-spread">
      <Contents/>
      <article className="lab-article">
        <div className="lab-abstract">
          <h2>Partial support, with a narrower advantage</h2>
          <p>Adaptive recovery brought back fewer excluded items than blanket recovery, but recovered fewer required items. {data.recovery_scope} {data.formal_status}</p>
          <dl className="lab-study-counts">
            <div><dt>Exploratory documents</dt><dd>{data.n_docs}</dd></div>
            <div><dt>Export methods compared</dt><dd>{ARMS.length}</dd></div>
            <div><dt>Output-unit judgments</dt><dd>{numberText(reviewed)}</dd></div>
          </dl>
        </div>

        <section className="lab-section" aria-labelledby="research-tradeoff">
          <div className="lab-section-top"><h2 id="research-tradeoff" tabIndex={-1}>The recovery trade-off</h2>
            <a className="lab-text-link" href="/api/research/document/metrics.csv">Metrics CSV <ArrowDownToLine size={15}/></a></div>
          <p className="lab-lead">Adaptive recovered {count(outcome(data, 'recovery', 'adaptive'))} missing required units. Blanket recovered {count(outcome(data, 'recovery', 'blanket'))} and brought back {avoided} more excluded items.</p>
          <div className="lab-chart-spread">
            <Chart data={data} name="recovery" label="Required content recovered" note="More is better"/>
            <Chart data={data} name="excluded_restoration" label="Excluded content made visible" note="Less is better"/>
          </div>
          <details className="lab-disclosure">
            <summary>How these comparisons were scored <Plus size={17} aria-hidden="true"/></summary>
            <div className="lab-detail"><p>Recovery counts previously missing required units that became usable. Exclusion counts previously absent items that became visible, including controls whose actions no longer worked. Both comparisons start from the experimental default PDF.</p>
              <figure><img src="/api/research/document/tradeoff.png" alt="Archived paired analysis of changes in required recovery and unwanted restoration between the experimental arms" loading="lazy"/><figcaption>The frozen paired analysis uses documents as clusters. Few documents contributed recovery opportunities.</figcaption></figure>
            </div>
          </details>
        </section>

        <section className="lab-section" aria-labelledby="research-design">
          <div className="lab-section-top"><h2 id="research-design" tabIndex={-1}>Experiment design</h2></div>
          <p className="lab-lead">Print styles can hide instructions, clip a section, or leave text extractable underneath a painted overlay. The evaluation compared what readers could use in the PDF with what the source intended to preserve.</p>
          <ol className="lab-method" aria-label="Evaluation sequence">
            <li><strong>Annotate the source</strong><ArrowRight size={16} aria-hidden="true"/><p>Identify required, optional and excluded information in synthetic fixtures and saved public pages.</p></li>
            <li><strong>Export four ways</strong><ArrowRight size={16} aria-hidden="true"/><p>Compare default print, screen media, blanket recovery and targeted local interventions.</p></li>
            <li><strong>Review before unmasking</strong><p>Seal the outputs, judge usability with the export labels hidden, then compare the arms.</p></li>
          </ol>
          <p className="lab-note">One AI-assisted reviewer completed the exploratory judgments. The study’s limitations describe the review and its custody controls.</p>
        </section>

        <section className="lab-section" aria-labelledby="research-results">
          <div className="lab-section-top"><h2 id="research-results" tabIndex={-1}>Experimental outcomes</h2>
            <a className="lab-text-link" href="/api/research/document/acceptance.md">Evaluation targets <ArrowUpRight size={15}/></a></div>
          <div className="lab-table-scroll" tabIndex={0} role="region" aria-label="Experimental outcomes table"><table className="lab-table">
            <thead><tr><th scope="col">Outcome</th><th scope="col">Target</th>{ARMS.map(arm => <th key={arm} scope="col" data-arm={arm}>{NAMES[arm]}</th>)}</tr></thead>
            <tbody>{METRICS.map(metric => <tr key={metric.key}><th scope="row">{metric.name}</th><td>{goalText(metric, data)}</td>
              {ARMS.map(arm => {const row = outcome(data, metric.key, arm); const gate = row?.exploratory_gate ?? ''
                return <td key={arm} data-arm={arm}><strong>{count(row, ' / ')}</strong>{gate && <small data-gate={gate}>{gate[0] + gate.slice(1).toLowerCase()}</small>}</td>
              })}</tr>)}</tbody>
          </table></div>
          <p className="lab-note">Layout uses the reviewer’s independent reference PDF. Paired recovery, exclusion and retention use the experimental default. Link preservation uses confirmed usable links in the source.</p>
        </section>

        <section className="lab-section" aria-labelledby="research-verification">
          <div className="lab-section-top"><h2 id="research-verification" tabIndex={-1}>Verification and abstention</h2>
            <a className="lab-text-link" href="/api/research/document/verification.md">Scoring notes <ArrowUpRight size={15}/></a></div>
          <p className="lab-lead">When adaptive verification made a positive call, it was usually correct. Recall and abstention describe the outcomes it did not confirm.</p>
          <dl className="lab-coverage">{coverage.map(metric => <div key={metric.name}>
            <dt>{metric.name}</dt><dd><b>{countRate(metric.n, metric.d)}</b><span>{metric.n}/{metric.d}</span></dd><dd className="lab-coverage-note">{metric.note}</dd>
          </div>)}</dl>
          <div className="lab-table-scroll" tabIndex={0} role="region" aria-label="Verification by export method"><table className="lab-table lab-verification-table">
            <thead><tr><th scope="col">Export method</th><th scope="col">Positive-decision precision</th><th scope="col">Recall including abstentions</th><th scope="col">Abstention on aligned units</th></tr></thead>
            <tbody>{ARMS.map(arm => {const row = data.accuracy['all/' + arm]; const [n, d] = precisionCounts(row)
              return <tr key={arm}><th scope="row">{NAMES[arm]}</th>
                <td>{countRate(n, d)} <small>{n}/{d}</small></td>
                <td>{countRate(row.tp, row.review_present)} <small>{row.tp}/{row.review_present}</small></td>
                <td>{countRate(row.engine_abstained, row.aligned)} <small>{row.engine_abstained}/{row.aligned}</small></td>
              </tr>})}</tbody>
          </table></div>
        </section>

        <section className="lab-section" aria-labelledby="research-cases">
          <div className="lab-section-top"><h2 id="research-cases" tabIndex={-1}>What the exported PDFs show</h2></div>
          <p className="lab-lead">These comparisons use the archived synthetic exports reviewed during the pilot.</p>
          <div className="lab-case-list">{CASES.map(item => <details className="lab-disclosure lab-case" key={item.id}>
            <summary><span><small>{item.code} · {item.result}</small>{item.title}</span><Plus size={17} aria-hidden="true"/></summary>
            <div className="lab-detail"><p>{item.description}</p>
              <div className="lab-artifacts">{item.arms.map(arm => <figure key={arm}>
                <img src={`/evidence/${item.code}-${arm}.png`} alt={`Crop from the first page of the archived ${NAMES[arm].toLowerCase()} PDF`} loading="lazy"/>
                <figcaption><a className="lab-text-link" href={`/api/research/archive/${item.id}/${arm}`}>{NAMES[arm]} PDF <ArrowDownToLine size={15}/></a></figcaption>
              </figure>)}</div>
            </div>
          </details>)}</div>
        </section>

        <section className="lab-section" aria-labelledby="research-limits">
          <div className="lab-section-top"><h2 id="research-limits" tabIndex={-1}>Experimental limitations</h2></div>
          <div className="lab-case-list">{data.limitations.map(line => {
            const [, title, explanation] = line.split('**')
            return <details className="lab-disclosure" key={line}>
              <summary>{title?.replace(/\.$/, '') || line}<Plus size={17} aria-hidden="true"/></summary>
              {explanation && <p className="lab-detail">{explanation.trim()}</p>}
            </details>
          })}</div>
        </section>
      </article>
    </div>
  </main>
}
